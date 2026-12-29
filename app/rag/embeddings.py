from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import get_settings


EMBEDDING_MODEL = "gemini-embedding-001"


def get_embedding_model() -> GoogleGenerativeAIEmbeddings:
    """Initialize Gemini embedding model."""

    settings = get_settings()

    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=settings.google_api_key,
    )


def generate_embeddings(
    texts: list[str],
) -> list[list[float]]:
    """Generate embeddings for multiple text chunks."""

    if not texts:
        return []

    embeddings = get_embedding_model()

    return embeddings.embed_documents(texts)