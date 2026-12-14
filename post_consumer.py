
import time
import logging
import uuid

from redis.exceptions import ResponseError

from app.core.config import settings
from app.core.redis_client import redis_client
from app.core.database import SessionLocal

from app.models.post import Post

from app.services.agent_matching import find_matching_agents
from app.services.notification_service import notify_matching_agents


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

STREAM_NAME = settings.REDIS_STREAM
GROUP_NAME = "post_processors"
CONSUMER_NAME = f"worker-{uuid.uuid4().hex[:8]}"


def create_consumer_group():
    try:
        redis_client.xgroup_create(
            name=STREAM_NAME,
            groupname=GROUP_NAME,
            id="0",
            mkstream=True
        )
        logger.info("Redis consumer group created.")

    except ResponseError as error:
        if "BUSYGROUP" in str(error):
            logger.info("Redis consumer group already exists.")
        else:
            raise


def process_post_event(event_id, event_data):

    event_type = event_data.get("event")
    post_id = event_data.get("post_id")

    logger.info(
        "Received event %s: %s",
        event_id,
        event_data
    )

    if event_type != "post.published":
        raise ValueError(f"Unknown event type: {event_type}")

    if not post_id:
        raise ValueError("Post ID is missing from the event.")

    db = SessionLocal()

    try:
        post = db.get(Post, post_id)

        if not post:
            raise ValueError(f"Post not found: {post_id}")

        logger.info(
            "Running agent matching for post: %s",
            post_id
        )

        result = find_matching_agents(db, post)

        # Detailed matching logs
        logger.info(
            "Matching completed. Candidates: %s, Matches: %s, Threshold: %s",
            result["total_candidates_evaluated"],
            result["total_matches"],
            result.get("threshold")
        )

        logger.info(
            "Evaluated agent scores: %s",
            [
                {
                    "company": agent.get("company"),
                    "agent_name": agent.get("agent_name"),
                    "score": agent.get("relevance_score"),
                    "relevant": agent.get("is_relevant")
                }
                for agent in result.get("evaluated_candidates", [])
            ]
        )

        # Send notifications to qualified agents
        notification_results = notify_matching_agents(
            db=db,
            post=post,
            matches=result["matches"]
        )

        successful_deliveries = sum(
            1 for item in notification_results
            if item["delivery"]["success"]
        )

        failed_deliveries = (
            len(notification_results) - successful_deliveries
        )

        logger.info(
            "Notification processing completed. Recipients: %s",
            len(notification_results)
        )

        logger.info(
            "Webhook delivery completed. Successful: %s, Failed: %s",
            successful_deliveries,
            failed_deliveries
        )

        return {
            "matching_result": result,
            "notification_results": notification_results
        }

    finally:
        db.close()


def run_consumer():

    create_consumer_group()

    logger.info(
        "Redis consumer started: %s",
        CONSUMER_NAME
    )

    while True:

        try:
            messages = redis_client.xreadgroup(
                groupname=GROUP_NAME,
                consumername=CONSUMER_NAME,
                streams={STREAM_NAME: ">"},
                count=5,
                block=5000
            )

            for stream, events in messages:

                for event_id, event_data in events:

                    try:
                        process_post_event(
                            event_id,
                            event_data
                        )

                        redis_client.xack(
                            STREAM_NAME,
                            GROUP_NAME,
                            event_id
                        )

                        logger.info(
                            "Event acknowledged: %s",
                            event_id
                        )

                    except Exception:
                        logger.exception(
                            "Failed to process event: %s",
                            event_id
                        )

        except KeyboardInterrupt:
            logger.info("Consumer stopped.")
            break

        except Exception:
            logger.exception("Redis consumer error.")
            time.sleep(3)


if __name__ == "__main__":
    run_consumer()
