import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

from atguigu.common.settings import get_settings

redis_client = redis.from_url(
    get_settings().redis_url or "redis://127.0.0.1:6379/0",
    decode_responses=True,
    socket_connect_timeout=0.4,
    retry=Retry(NoBackoff(), 0),
    health_check_interval=15,
)
