"""Initial listening schema. Additive only: use a separate database per service."""

import sqlalchemy as sa
from alembic import op
from atguigu.app.models.models import DOCUMENT, Base

revision = "001_audio"
down_revision = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind, checkfirst=True)

    inspector = sa.inspect(bind)
    for table, attrs in {
        "messages": {"turn_id": sa.String(80)},
        "conversation_turns": {
            "response_mode": sa.String(12),
            "state_version": sa.Integer(),
            "lease_until": sa.DateTime(timezone=True),
            "finished_at": sa.DateTime(timezone=True),
            "result": DOCUMENT,
            "diagnostics": DOCUMENT,
        },
    }.items():
        existing = {v["name"] for v in inspector.get_columns(table)}
        for name, kind in attrs.items():
            if name in existing:
                continue
            default = {"response_mode": "async", "state_version": "0"}.get(name)
            op.add_column(
                table,
                sa.Column(name, kind, nullable=default is None, server_default=default),
            )
    if not any(
        x["name"] == "ix_messages_turn_id" for x in inspector.get_indexes("messages")
    ):
        op.create_index("ix_messages_turn_id", "messages", ["turn_id"])


def downgrade():
    raise RuntimeError("No automatic table deletion. Restore a backup to roll back.")
