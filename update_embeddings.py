
from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.post import Post
from app.services.embeddings import (
    generate_agent_embedding,
    generate_post_embedding
)


db = SessionLocal()

try:
    agents = db.query(Agent).filter(
        Agent.embedding.is_(None)
    ).all()

    for agent in agents:
        embedding = generate_agent_embedding(
            agent.interests,
            agent.description
        )

        agent.embedding = embedding

        print(
            f"Generated embedding for {agent.name}: "
            f"{len(embedding)} dimensions"
        )

    posts = db.query(Post).filter(
        Post.embedding.is_(None)
    ).all()

    for post in posts:
        embedding = generate_post_embedding(
            post.title,
            post.content
        )

        post.embedding = embedding

        print(
            f"Generated embedding for {post.title}: "
            f"{len(embedding)} dimensions"
        )

    db.flush()
    db.commit()

    print("\nDatabase commit successful!")

    # Verify saved embeddings using a fresh session
    db.close()
    db = SessionLocal()

    saved_agents = db.query(Agent).all()

    for agent in saved_agents:
        print(
            f"Agent: {agent.name} | "
            f"Embedding saved: {agent.embedding is not None}"
        )

    saved_posts = db.query(Post).all()

    for post in saved_posts:
        print(
            f"Post: {post.title} | "
            f"Embedding saved: {post.embedding is not None}"
        )

except Exception as error:
    db.rollback()
    print("Error:", repr(error))

finally:
    db.close()
