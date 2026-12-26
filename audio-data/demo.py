"""Non-destructive schema bootstrap for an empty database and deterministic sample data."""

from datetime import timedelta
from pathlib import Path

from app.database import db_cursor
from app.utils import local_now

ROOT = Path(__file__).parent
BOOKS = [
    (
        "山谷来信",
        "有声故事",
        "audiobook",
        "小满收到一封特别的信，循着一张旧地图走进山谷。三段原创短篇，带你听见远方的回声。",
        "林小满",
        "悦听·合成朗读",
    ),
    (
        "雾港来客",
        "悬疑推理",
        "audiobook",
        "末班轮渡停靠在无人码头，一把钥匙牵出尘封的谜案。",
        "李桥",
        "白露",
    ),
    (
        "海风电台",
        "城市生活",
        "podcast",
        "沿海小城的街角访谈，听陌生人说起故乡。",
        "苏棠",
        "苏棠",
    ),
    (
        "月落长安",
        "古风剧场",
        "radio",
        "夜鼓声起，一场跨越千年的相遇。",
        "陆青",
        "南星、周白",
    ),
    (
        "摄影的第一课",
        "人文艺术",
        "course",
        "面向零基础爱好者，从光影与构图开始。",
        "路遥川",
        "路遥川",
    ),
    (
        "森林慢行",
        "自然随笔",
        "audiobook",
        "沿着溪谷散步，辨认林地的四季。",
        "陈木",
        "夏禾",
    ),
    (
        "第七码头",
        "悬疑推理",
        "radio",
        "一张消失的船票与七位证人的证言。",
        "江冬",
        "向晚、石青",
    ),
    (
        "把时间还给自己",
        "成长课堂",
        "course",
        "为忙碌的上班族准备的时间管理入门。",
        "程诺",
        "程诺",
    ),
    (
        "夜航手记",
        "旅行见闻",
        "podcast",
        "一座城市，一段旅途，和一个难忘的夜晚。",
        "予安",
        "予安",
    ),
    (
        "星河以北",
        "科幻空间",
        "audiobook",
        "一艘沉默的飞船穿过星云边缘。",
        "白川",
        "夏禾",
    ),
    (
        "雨中的钟楼",
        "悬疑推理",
        "audiobook",
        "钟声从第十三层传来，可这里明明只有十二层。",
        "沈津",
        "江岩",
    ),
    (
        "厨房里的春天",
        "生活方式",
        "podcast",
        "新鲜食材，寻常家宴，来自四方的春日食单。",
        "叶笙",
        "叶笙",
    ),
]


def bootstrap():
    with db_cursor() as (_, c):
        c.execute("SHOW TABLES")
        if not c.fetchall():
            c.execute("SET FOREIGN_KEY_CHECKS=0")
            for sql in (ROOT / "sql/audio.sql").read_text("utf8").split(";"):
                if sql.strip():
                    c.execute(sql)
            c.execute("SET FOREIGN_KEY_CHECKS=1")
        c.execute((ROOT / "sql/service_operations.sql").read_text("utf8"))


def seed():
    now = local_now()
    yesterday = now - timedelta(days=1)
    with db_cursor() as (_, c):

        def add(table, **row):
            cols = ",".join(row)
            c.execute(
                f"INSERT INTO {table} ({cols}) VALUES ({','.join(['%s'] * len(row))})",
                tuple(row.values()),
            )
            return c.lastrowid

        c.execute("SELECT id,user_no FROM user_account WHERE id IN (910001,910002)")
        users = c.fetchall()
        if users:
            if {r["id"]: r["user_no"] for r in users} != {
                910001: "YT001",
                910002: "YT002",
            }:
                raise RuntimeError("演示账号 ID 已被占用，请使用独立数据库")
            c.execute(
                "UPDATE play_session SET play_start_at=%s,play_end_at=%s WHERE session_no='YT_PREVIOUS'",
                (yesterday - timedelta(seconds=12), yesterday),
            )
            return
        ch = add(
            "dim_channel",
            channel_code="YT_WEB",
            channel_name="悦听网页",
            channel_type="web",
        )
        lang = add("dim_language", language_code="yt-zh", language_name="普通话")
        c.execute("SELECT id FROM dim_currency WHERE currency_code='CNY'")
        if not c.fetchone():
            add("dim_currency", currency_code="CNY", currency_name="人民币", symbol="¥")
        for i, name in enumerate(["小满", "听友阿青"], 1):
            add(
                "user_account",
                id=910000 + i,
                user_no=f"YT00{i}",
                nickname=name,
                register_channel_id=ch,
            )
        add(
            "member_account",
            user_id=910001,
            member_level="vip",
            member_status="active",
            valid_from=yesterday,
            valid_to=now + timedelta(days=90),
        )
        add(
            "vip_plan",
            plan_code="YT_MONTH",
            plan_name="悦听月卡",
            member_level="vip",
            duration_days=30,
            currency_code="CNY",
            sale_price_amount=15,
            original_price_amount=20,
            benefit_payload='{"权益":"畅听会员专区"}',
        )
        rank = add(
            "ranking_list",
            ranking_code="YT_HOT",
            ranking_name="悦听人气榜",
            ranking_type="hot_album",
            period_type="weekly",
        )
        albums = []
        for n, (title, category, kind, summary, author, host) in enumerate(BOOKS, 1):
            code = f"YT_{n:02d}"
            cat = add(
                "dim_audio_category",
                category_code=code,
                category_name=category,
                category_level=1,
                category_type=kind,
                sort_no=n,
            )
            lengths = [30, 28, 25] if n == 1 else [960 + n * 31, 820 + n * 25]
            aid = add(
                "audio_album",
                album_code=code,
                album_title=title,
                album_type=kind,
                category_id=cat,
                language_id=lang,
                cover_url=f"/covers/{n}.svg",
                summary=summary,
                album_status="published",
                publish_status="completed",
                track_count=len(lengths),
                total_duration_seconds=sum(lengths),
                play_count=1683200 - n * 92144,
                rating_score=9.9 - n % 6 * 0.2,
                published_at=now - timedelta(days=n),
            )
            albums.append(aid)
            au = add(
                "content_author",
                author_code=code,
                author_name=author,
                author_type="person",
            )
            na = add(
                "content_narrator",
                narrator_code=code,
                narrator_name=host,
                contract_type="independent",
            )
            add("album_author_rel", album_id=aid, author_id=au, author_role="author")
            add(
                "album_narrator_rel",
                album_id=aid,
                narrator_id=na,
                narrator_role="primary",
            )
            add(
                "album_price_rule",
                album_id=aid,
                price_type="free"
                if n == 1
                else "album_paid"
                if n in [2, 5, 7]
                else "vip_free",
                currency_code="CNY",
                album_price_amount=19 if n in [2, 5, 7] else 0,
                effective_from=yesterday,
            )
            add(
                "ranking_item",
                ranking_id=rank,
                stat_date=now.date(),
                target_type="album",
                target_id=aid,
                rank_no=n,
                score_value=100 - n,
            )
            for j, seconds in enumerate(lengths, 1):
                track = add(
                    "audio_track",
                    album_id=aid,
                    track_no=j,
                    track_title=["山间来信", "老邮局", "回声"][j - 1]
                    if n == 1
                    else title + f" · 第{j}集",
                    duration_seconds=seconds,
                    free_flag=int(n == 1),
                    track_status="published",
                    published_at=yesterday,
                )
                if n == 1:
                    add(
                        "track_audio_file",
                        track_id=track,
                        file_code="YT_AUDIO_" + str(j),
                        file_url=f"/audio/{j}.wav",
                        file_format="wav",
                        bitrate_kbps=353,
                        sample_rate_hz=22050,
                        file_size_bytes=seconds * 44100,
                        duration_seconds=seconds,
                        file_status="available",
                    )
                    if j == 1:
                        add(
                            "user_bookshelf",
                            user_id=910001,
                            album_id=aid,
                            shelf_status="favorited",
                            last_track_id=track,
                            last_position_seconds=12,
                        )
                        add(
                            "listening_progress",
                            user_id=910001,
                            album_id=aid,
                            track_id=track,
                            position_seconds=12,
                            duration_seconds=seconds,
                            last_played_at=yesterday,
                        )
                        add(
                            "play_session",
                            session_no="YT_PREVIOUS",
                            user_id=910001,
                            album_id=aid,
                            track_id=track,
                            channel_id=ch,
                            end_position_seconds=12,
                            played_seconds=12,
                            play_start_at=yesterday - timedelta(seconds=12),
                            play_end_at=yesterday,
                            play_status="interrupted",
                        )
        for i, n in enumerate([2, 5, 7, 2], 1):
            paid = i != 3
            oid = add(
                "content_order",
                order_no=f"ORD2024050101{i - 1}",
                user_id=910002 if i == 4 else 910001,
                channel_id=ch,
                currency_code="CNY",
                order_type="album",
                order_status="paid" if paid else "created",
                total_amount=19,
                payable_amount=19,
                paid_at=yesterday if paid else None,
            )
            add(
                "content_order_item",
                order_id=oid,
                item_type="album",
                album_id=albums[n - 1],
                item_name=BOOKS[n - 1][0],
                quantity=1,
                unit_price_amount=19,
                payable_amount=19,
            )
            if paid:
                add(
                    "payment_record",
                    payment_no=f"YT_PAY_{i}",
                    pay_subject_type="content_order",
                    pay_subject_id=oid,
                    payment_channel="alipay",
                    currency_code="CNY",
                    payment_amount=19,
                    payment_status="success",
                    paid_at=yesterday,
                )


if __name__ == "__main__":
    bootstrap()
    seed()
