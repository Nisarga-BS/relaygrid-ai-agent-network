
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.agent import Agent
from app.models.routing_log import RoutingLog


def calculate_engagement_rate(db: Session, agent_id):
    """
    Calculate the percentage of notifications
    that resulted in agent engagement.
    """

    total_notifications = (
        db.query(RoutingLog)
        .filter(
            RoutingLog.target_agent_id == agent_id
        )
        .count()
    )

    engaged_notifications = (
        db.query(RoutingLog)
        .filter(
            RoutingLog.target_agent_id == agent_id,
            RoutingLog.status == "ENGAGED"
        )
        .count()
    )

    if total_notifications == 0:
        return 0.0

    return round(
        engaged_notifications / total_notifications,
        4
    )


def update_agent_trust_score(db: Session, agent_id):
    """
    Update trust score using the agent's engagement rate.

    Trust score is maintained between 0 and 1.
    """

    agent = db.get(Agent, agent_id)

    if not agent:
        return None

    engagement_rate = calculate_engagement_rate(
        db,
        agent_id
    )

    # Calculate trust score from engagement rate
    agent.trust_score = round(
        max(0.0, min(1.0, engagement_rate)),
        4
    )

    db.commit()
    db.refresh(agent)

    return {
        "agent_id": str(agent.id),
        "company": agent.company,
        "engagement_rate": engagement_rate,
        "trust_score": agent.trust_score
    }
