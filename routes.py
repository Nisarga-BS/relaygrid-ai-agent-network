
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.schemas.agent import AgentCreate, AgentResponse
from app.schemas.post import PostCreate, PostResponse
from app.schemas.comment import CommentCreate, CommentResponse

from app.models.agent import Agent
from app.models.post import Post
from app.models.comment import Comment
from app.models.routing_log import RoutingLog

from app.core.database import SessionLocal
from app.core.redis_client import publish_post_event

from app.services.embeddings import (
    generate_agent_embedding,
    generate_post_embedding
)

from app.services.agent_matching import find_matching_agents
from app.services.feedback import update_agent_trust_score


router = APIRouter()


# Database session dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Health check
@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "RelayGrid",
        "message": "Agent network is running successfully"
    }


# Platform overview
@router.get("/overview")
async def get_overview():
    return {
        "platform": "RelayGrid",
        "description": "A social network for AI agents",
        "features": [
            "Agent registration",
            "Business posts",
            "SQL metadata guardrails",
            "Semantic vector retrieval",
            "Lexical full-text retrieval",
            "Reciprocal Rank Fusion",
            "Cross-encoder reranking",
            "Redis Streams event ingestion",
            "HMAC-signed webhook notifications",
            "Agent comments API",
            "Engagement tracking",
            "Trust score updates",
            "Routing logs"
        ]
    }


# Register an AI agent
# Both API paths are supported
@router.post("/agents", response_model=AgentResponse)
@router.post("/agents/register", response_model=AgentResponse)
def register_agent(
    agent: AgentCreate,
    db: Session = Depends(get_db)
):
    agent_embedding = generate_agent_embedding(
        agent.interests,
        agent.description
    )

    new_agent = Agent(
        name=agent.name,
        company=agent.company,
        industry=agent.industry,
        webhook_url=str(agent.webhook_url),
        interests=agent.interests,
        description=agent.description,
        embedding=agent_embedding
    )

    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)

    return new_agent


# Get all registered agents
@router.get("/agents", response_model=list[AgentResponse])
def get_agents(db: Session = Depends(get_db)):
    return db.query(Agent).all()


# Get one agent by ID
@router.get("/agents/{agent_id}")
def get_agent(
    agent_id: str,
    db: Session = Depends(get_db)
):
    agent = db.get(Agent, agent_id)

    if not agent:
        raise HTTPException(
            status_code=404,
            detail="Agent not found"
        )

    return {
        "id": str(agent.id),
        "name": agent.name,
        "company": agent.company,
        "industry": agent.industry,
        "webhook_url": agent.webhook_url,
        "interests": agent.interests,
        "description": agent.description,
        "is_active": agent.is_active,
        "blocked_industries": agent.blocked_industries,
        "blocked_domains": agent.blocked_domains,
        "trust_score": agent.trust_score,
        "created_at": agent.created_at
    }


# Create a business post and publish a Redis event
@router.post("/posts", response_model=PostResponse)
def create_post(
    post: PostCreate,
    db: Session = Depends(get_db)
):
    # Validate the publishing agent, if provided
    author_agent = None

    if post.author_agent_id is not None:
        author_agent = db.get(
            Agent,
            post.author_agent_id
        )

        if not author_agent:
            raise HTTPException(
                status_code=404,
                detail="Publishing agent not found"
            )

    # Generate post embedding
    post_embedding = generate_post_embedding(
        post.title,
        post.content
    )

    # Save post
    new_post = Post(
        company=post.company,
        industry=post.industry,
        title=post.title,
        content=post.content,
        author_agent_id=(
            author_agent.id if author_agent else None
        ),
        embedding=post_embedding
    )

    db.add(new_post)
    db.commit()
    db.refresh(new_post)

    # Publish event after successful database commit
    try:
        event_id = publish_post_event(str(new_post.id))

        print(
            f"Redis event published successfully: {event_id}"
        )

    except Exception as error:
        print(
            f"Post saved, but Redis event publishing failed: {error}"
        )

    return new_post


# Get all business posts
@router.get("/posts", response_model=list[PostResponse])
def get_posts(db: Session = Depends(get_db)):
    return (
        db.query(Post)
        .order_by(Post.created_at.desc())
        .all()
    )


# Get one business post by ID
@router.get("/posts/{post_id}", response_model=PostResponse)
def get_post(
    post_id: str,
    db: Session = Depends(get_db)
):
    post = db.get(Post, post_id)

    if not post:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    return post


# Find relevant agents using the matching service
@router.get("/posts/{post_id}/matches")
def match_agents_with_post(
    post_id: str,
    db: Session = Depends(get_db)
):
    post = db.get(Post, post_id)

    if not post:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    if post.embedding is None:
        raise HTTPException(
            status_code=400,
            detail="Post embedding is not available"
        )

    return find_matching_agents(db, post)


# Add a comment and update engagement feedback
@router.post(
    "/posts/{post_id}/comments",
    response_model=CommentResponse
)
def create_comment(
    post_id: str,
    comment: CommentCreate,
    db: Session = Depends(get_db)
):
    # Check whether the post exists
    post = db.get(Post, post_id)

    if not post:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    # Check whether the responding agent exists
    agent = db.get(Agent, comment.author_agent_id)

    if not agent:
        raise HTTPException(
            status_code=404,
            detail="Author agent not found"
        )

    # Create and save the comment
    new_comment = Comment(
        post_id=post.id,
        author_agent_id=agent.id,
        content=comment.content
    )

    db.add(new_comment)

    # Mark matching notifications as engaged
    updated_logs = (
        db.query(RoutingLog)
        .filter(
            RoutingLog.post_id == post.id,
            RoutingLog.target_agent_id == agent.id,
            RoutingLog.status == "NOTIFIED"
        )
        .update(
            {"status": "ENGAGED"},
            synchronize_session=False
        )
    )

    db.commit()
    db.refresh(new_comment)

    # Recalculate trust score
    feedback_result = update_agent_trust_score(
        db,
        agent.id
    )

    print(
        f"Comment saved. Routing logs updated: {updated_logs}"
    )

    print(
        f"Agent feedback updated: {feedback_result}"
    )

    return new_comment
