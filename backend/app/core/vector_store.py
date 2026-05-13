import chromadb
from chromadb.config import Settings
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_client = None


async def init_vector_store():
    global _client
    try:
        _client = chromadb.HttpClient(
            host=settings.CHROMA_HOST or "127.0.0.1",
            port=settings.CHROMA_PORT or 8001,
            settings=Settings(anonymized_telemetry=False)
        )

        _client.heartbeat()
        logger.info("ChromaDB connected successfully")

    except Exception as e:
        logger.error(f"ChromaDB connection failed: {e}")
        raise RuntimeError("ChromaDB must be running before FastAPI starts")


def get_vector_client():
    if _client is None:
        raise RuntimeError("Vector store not initialized. Call init_vector_store() first.")
    return _client


def get_or_create_collection(team_id: str):
    client = get_vector_client()
    collection_name = f"team_{team_id.replace('-', '_')}"
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )


def get_admin_collection():
    client = get_vector_client()
    return client.get_or_create_collection(
        name="all_teams",
        metadata={"hnsw:space": "cosine"}
    )
