
import redis

from app.core.config import settings


redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=None
)


def check_redis_connection():
    try:
        return redis_client.ping()
    except redis.RedisError as error:
        print(f"Redis connection failed: {error}")
        return False


def publish_post_event(post_id: str):
    event_data = {
        "event": "post.published",
        "post_id": post_id
    }

    return redis_client.xadd(
        settings.REDIS_STREAM,
        event_data
    )
