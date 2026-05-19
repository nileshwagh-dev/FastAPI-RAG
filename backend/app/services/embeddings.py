import httpx
import asyncio
from typing import List
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None
_client_lock = asyncio.Lock()

# 🚀 GLOBAL LIMIT (IMPORTANT FIX)
GLOBAL_EMBED_SEMAPHORE = asyncio.Semaphore(2)


# ─────────────────────────────
# CLIENT (OPTIMIZED)
# ─────────────────────────────
async def get_http_client():
    global _client

    if _client is None:
        async with _client_lock:
            if _client is None:
                limits = httpx.Limits(
                    max_connections=10,
                    max_keepalive_connections=5
                )

                _client = httpx.AsyncClient(
                    timeout=httpx.Timeout(60.0, connect=10.0),
                    limits=limits
                )

    return _client


# ─────────────────────────────
# EMBEDDINGS (FIXED)
# ─────────────────────────────
async def get_embeddings(texts: List[str]) -> List[List[float]]:

    client = await get_http_client()

    async def embed_one(text: str):

        async with GLOBAL_EMBED_SEMAPHORE:

            payload = {
                "model": settings.OLLAMA_EMBED_MODEL,
                "prompt": text
            }

            try:
                response = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                    json=payload
                )

                if response.status_code != 200:
                    logger.error(f"Ollama error: {response.text}")
                    return [0.0] * 768  # fallback vector

                data = response.json()

                return data.get("embedding", [0.0] * 768)

            except Exception as e:
                logger.error(f"Embedding failed: {e}")
                return [0.0] * 768

    # 🚀 CRITICAL FIX: limit concurrency properly
    tasks = [embed_one(t) for t in texts]

    return await asyncio.gather(*tasks)


# ─────────────────────────────
# SINGLE EMBEDDING (SAFE)
# ─────────────────────────────
async def get_single_embedding(text: str) -> List[float]:
    return (await get_embeddings([text]))[0]


# ─────────────────────────────
# CLEANUP
# ─────────────────────────────
async def close_http_client():
    global _client
    if _client:
        await _client.aclose()
        _client = None
