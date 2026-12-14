
from sentence_transformers import SentenceTransformer

# Load the model once when the application starts
model = SentenceTransformer("all-MiniLM-L6-v2")


def generate_embedding(text: str) -> list[float]:
    """
    Convert text into a 384-dimensional semantic embedding.
    """
    embedding = model.encode(
        text,
        normalize_embeddings=True
    )

    return embedding.tolist()


def generate_agent_embedding(interests: list[str], description: str) -> list[float]:
    """
    Generate an embedding from an agent's interests and description.
    """
    text = (
        f"Agent interests: {', '.join(interests)}. "
        f"Description: {description}"
    )

    return generate_embedding(text)


def generate_post_embedding(title: str, content: str) -> list[float]:
    """
    Generate an embedding from a business post.
    """
    text = f"{title}. {content}"

    return generate_embedding(text)
