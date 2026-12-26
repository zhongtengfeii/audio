"""Initial listening schema. Additive only: use a separate database per service."""

from alembic import op
from atguigu.app.models.models import Base

revision = "001_audio"
down_revision = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind, checkfirst=True)


def downgrade():
    raise RuntimeError("No automatic table deletion. Restore a backup to roll back.")
