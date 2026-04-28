import chromadb
from chromadb.config import Settings as ChromaSettings
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_client = None


async def init_vector_store():
    global _client
    try:
        _client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        _client.heartbeat()
        logger.info("ChromaDB connected successfully")
    except Exception as e:
        logger.error(f"ChromaDB connection failed: {e}")
        # Fallback to local persistent client
        _client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        logger.info("ChromaDB using local persistent mode")


def get_vector_client():
    return _client


def get_or_create_collection(team_id: str):
    """Each team gets their own ChromaDB collection for isolation."""
    collection_name = f"team_{team_id.replace('-', '_')}"
    return _client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )


def get_admin_collection():
    """Special collection for cross-team queries."""
    return _client.get_or_create_collection(
        name="all_teams",
        metadata={"hnsw:space": "cosine"}
    )
