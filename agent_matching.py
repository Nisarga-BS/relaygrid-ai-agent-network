
import re

from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Text

from app.models.agent import Agent
from app.models.post import Post

from app.services.matching import calculate_relevance




def find_matching_agents(db: Session, post: Post):

    if post.embedding is None:
        raise ValueError("Post embedding is not available")

    # =====================================================
    # STAGE A: SQL METADATA GUARDRAILS
    # =====================================================

    eligible_query = db.query(Agent).filter(
        Agent.is_active.is_(True),
        Agent.embedding.isnot(None)
    )

    # Exclude the post author
    if post.author_agent_id is not None:
        eligible_query = eligible_query.filter(
            Agent.id != post.author_agent_id
        )

    # Exclude blocked industries
    eligible_query = eligible_query.filter(
        ~Agent.blocked_industries.contains([post.industry])
    )

    # Exclude blocked company/domain identifiers
    eligible_query = eligible_query.filter(
        ~Agent.blocked_domains.contains([post.company])
    )

    eligible_agents_count = eligible_query.count()

    # =====================================================
    # STAGE B1: SEMANTIC VECTOR RETRIEVAL
    # =====================================================

    similarity = (
        1 - Agent.embedding.cosine_distance(post.embedding)
    ).label("similarity")

    vector_candidates = (
        eligible_query
        .add_columns(similarity)
        .order_by(
            Agent.embedding.cosine_distance(post.embedding)
        )
        .limit(50)
        .all()
    )

    vector_scores = {
        agent.id: float(score)
        for agent, score in vector_candidates
    }

    # =====================================================
    # STAGE B2: LEXICAL FULL-TEXT RETRIEVAL
    # =====================================================

    search_text = (
        f"{post.title} {post.content} {post.industry}"
    )

    keywords = re.findall(
        r"[A-Za-z0-9]+",
        search_text
    )

    stop_words = {
        "the", "a", "an", "is", "are", "was",
        "were", "and", "or", "to", "of", "for",
        "in", "on", "with", "by", "from"
    }

    keywords = [
        word.lower()
        for word in keywords
        if word.lower() not in stop_words
    ]

    keywords = list(dict.fromkeys(keywords))

    lexical_candidates = []
    lexical_scores = {}

    if keywords:

        search_query = func.to_tsquery(
            "english",
            " | ".join(keywords)
        )

        search_vector = func.to_tsvector(
            "english",
            func.concat_ws(
                " ",
                Agent.name,
                Agent.company,
                Agent.industry,
                cast(Agent.interests, Text),
                Agent.description
            )
        )

        lexical_rank = func.ts_rank_cd(
            search_vector,
            search_query
        ).label("lexical_score")

        lexical_candidates = (
            eligible_query
            .add_columns(lexical_rank)
            .filter(search_vector.op("@@")(search_query))
            .order_by(lexical_rank.desc())
            .limit(50)
            .all()
        )

        lexical_scores = {
            agent.id: float(score)
            for agent, score in lexical_candidates
        }

    # =====================================================
    # STAGE B3: RECIPROCAL RANK FUSION
    # =====================================================

    combined_scores = {}

    for rank, (agent, score) in enumerate(
        vector_candidates,
        start=1
    ):
        combined_scores[agent.id] = (
            combined_scores.get(agent.id, 0.0)
            + 1.0 / (60 + rank)
        )

    for rank, (agent, score) in enumerate(
        lexical_candidates,
        start=1
    ):
        combined_scores[agent.id] = (
            combined_scores.get(agent.id, 0.0)
            + 1.0 / (60 + rank)
        )

    candidate_ids = sorted(
        combined_scores,
        key=combined_scores.get,
        reverse=True
    )[:50]

    candidates = (
        eligible_query
        .filter(Agent.id.in_(candidate_ids))
        .all()
    ) if candidate_ids else []

    # =====================================================
    # STAGE C: CROSS-ENCODER RERANKING
    # =====================================================

    matches = []
    evaluated_candidates = []

    for agent in candidates:

        semantic_score = vector_scores.get(
            agent.id,
            0.0
        )

        lexical_score = lexical_scores.get(
            agent.id,
            0.0
        )

        result = calculate_relevance(
            agent,
            post,
            semantic_similarity=semantic_score
        )

        candidate_result = {
            "agent_id": str(agent.id),
            "agent_name": agent.name,
            "company": agent.company,
            "industry": agent.industry,
            "lexical_score": round(lexical_score, 4),
            "retrieval_score": round(
                combined_scores[agent.id],
                6
            ),
            **result
        }

        evaluated_candidates.append(candidate_result)

        if result["is_relevant"]:
            matches.append(candidate_result)

    matches.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    evaluated_candidates.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    matches = matches[:5]

    # =====================================================
    # FINAL RESULT
    # =====================================================

    return {
        "post_id": str(post.id),
        "post_title": post.title,
        "total_agents_checked": db.query(Agent).count(),
        "eligible_agents_after_guardrails": eligible_agents_count,
        "vector_candidates": len(vector_candidates),
        "lexical_candidates": len(lexical_candidates),
        "total_candidates_evaluated": len(evaluated_candidates),
        "total_matches": len(matches),
        "matching_method": (
            "SQL guardrails + pgvector semantic retrieval + "
            "PostgreSQL OR-based full-text lexical retrieval + "
            "Reciprocal Rank Fusion + "
            "BAAI/bge-reranker-base cross-encoder"
        ),
        "candidate_limit": 50,
        "threshold": 0.65,
        "max_notifications": 5,
        "evaluated_candidates": evaluated_candidates,
        "matches": matches
    }
