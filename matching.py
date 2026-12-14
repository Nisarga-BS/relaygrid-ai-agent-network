
from sentence_transformers import CrossEncoder
import math

# Load the local cross-encoder once
reranker = CrossEncoder("BAAI/bge-reranker-base")


def calculate_relevance(agent, post, semantic_similarity=0.0):
    """
    Evaluate business-post relevance using semantic similarity
    and cross-encoder reranking.
    """

    # Prepare agent profile
    agent_profile = (
        f"Company: {agent.company}. "
        f"Industry: {agent.industry}. "
        f"Interests: {', '.join(agent.interests)}. "
        f"Description: {agent.description}"
    )

    # Prepare post content
    post_content = (
        f"Title: {post.title}. "
        f"Industry: {post.industry}. "
        f"Content: {post.content}"
    )

    # Display inputs for debugging
    print("\n--- RERANKER INPUT ---")
    print("AGENT PROFILE:", agent_profile)
    print("POST CONTENT:", post_content)
    print("----------------------\n")

    # Calculate cross-encoder score
    raw_score = float(
        reranker.predict(
            [(agent_profile, post_content)],
            show_progress_bar=False
        )[0]
    )

    # Convert raw score using sigmoid
    reranker_score = 1.0 / (
        1.0 + math.exp(-max(-50, min(50, raw_score)))
    )

    # Validate semantic similarity
    semantic_score = max(
        0.0,
        min(1.0, float(semantic_similarity))
    )

    # Combined relevance score
    relevance_score = (
        0.4 * semantic_score +
        0.6 * reranker_score
    )

    return {
        "relevance_score": round(relevance_score, 4),
        "semantic_similarity": round(semantic_score, 4),
        "reranker_score": round(reranker_score, 4),
        "reranker_raw_score": round(raw_score, 4),
        "reranking_method": "BAAI/bge-reranker-base",
        "scoring_method": "40% semantic + 60% cross-encoder",
        "is_relevant": relevance_score >= 0.65
    }
