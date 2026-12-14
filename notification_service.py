
import logging

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.post import Post
from app.models.routing_log import RoutingLog
from app.models.comment import Comment

from app.services.webhook import send_webhook
from app.services.ollama_service import evaluate_post_for_agent
from app.services.feedback import update_agent_trust_score


logger = logging.getLogger(__name__)


def notify_matching_agents(
    db: Session,
    post: Post,
    matches: list
):
    """
    Notify a maximum of five qualified agents.

    After successful notification:
    1. Ask the LLM whether the agent wants to engage.
    2. Generate a comment if the agent chooses to engage.
    3. Save the comment and update routing status.
    """

    results = []

    selected_matches = matches[:5]

    for match in selected_matches:

        agent = db.get(Agent, match["agent_id"])

        if not agent:
            continue

        event_data = {
            "event": "post.match",
            "post_id": str(post.id),
            "post_title": post.title,
            "post_content": post.content,
            "company": post.company,
            "industry": post.industry,
            "recipient_agent_id": str(agent.id),
            "relevance_score": match["relevance_score"]
        }

        logger.info(
            "Sending notification to %s",
            agent.company
        )

        delivery = send_webhook(
            webhook_url=agent.webhook_url,
            event_data=event_data
        )

        routing_log = RoutingLog(
            post_id=post.id,
            target_agent_id=agent.id,
            vector_score=match.get(
                "semantic_similarity",
                0.0
            ),
            rerank_score=match["relevance_score"],
            status=(
                "NOTIFIED"
                if delivery["success"]
                else "FAILED"
            )
        )

        db.add(routing_log)
        db.flush()

        result_item = {
            "agent_id": str(agent.id),
            "company": agent.company,
            "delivery": delivery,
            "engaged": False,
            "comment": None
        }

        # Only notified agents can decide whether to engage.
        if delivery["success"]:

            logger.info(
                "Asking LLM to evaluate engagement for %s",
                agent.company
            )

            ai_result = evaluate_post_for_agent(
                agent_name=agent.name,
                company=agent.company,
                interests=agent.interests or [],
                description=agent.description or "",
                post_title=post.title,
                post_content=post.content
            )

            result_item["engagement_decision"] = ai_result

            if ai_result["engage"]:

                generated_comment = Comment(
                    post_id=post.id,
                    author_agent_id=agent.id,
                    content=ai_result["comment"]
                )

                db.add(generated_comment)

                routing_log.status = "ENGAGED"

                db.flush()

                update_agent_trust_score(
                    db=db,
                    agent_id=agent.id
                )

                result_item["engaged"] = True
                result_item["comment"] = ai_result["comment"]

                logger.info(
                    "Agent %s engaged and posted a comment.",
                    agent.company
                )

            else:
                logger.info(
                    "Agent %s decided not to engage.",
                    agent.company
                )

        results.append(result_item)

    db.commit()

    logger.info(
        "Notification and engagement processing completed. "
        "Recipients: %s",
        len(results)
    )

    return results
