import httpx
from typing import List
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)


async def get_embeddings(texts: List[str]) -> List[List[float]]:
    """Get embeddings for a list of texts using Ollama."""
    embeddings = []
    async with httpx.AsyncClient(timeout=120.0) as client:
        for text in texts:
            try:
                response = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                    json={"model": settings.OLLAMA_EMBED_MODEL, "prompt": text}
                )
                response.raise_for_status()
                data = response.json()
                embeddings.append(data["embedding"])
            except Exception as e:
                logger.error(f"Embedding error: {e}")
                # Return zero vector as fallback
                embeddings.append([0.0] * 768)
    return embeddings


async def get_single_embedding(text: str) -> List[float]:
    result = await get_embeddings([text])
    return result[0]
