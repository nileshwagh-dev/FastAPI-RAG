import httpx
import asyncio
from typing import List
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None
_client_lock = asyncio.Lock()


# ─────────────────────────────
# SAFE CLIENT INIT
# ─────────────────────────────
async def get_http_client():
    global _client

    if _client is None:
        async with _client_lock:
            if _client is None:
                _client = httpx.AsyncClient(
                    timeout=httpx.Timeout(120.0, connect=10.0)
                )

    return _client


# ─────────────────────────────
# EMBEDDINGS
# ─────────────────────────────
async def get_embeddings(texts: List[str]) -> List[List[float]]:

    # ⚠️ IMPORTANT: reduce concurrency (Ollama crashes above 1–2)
    semaphore = asyncio.Semaphore(4)

    client = await get_http_client()

    async def embed_one(text: str):

        async with semaphore:

            payload = {
                "model": settings.OLLAMA_EMBED_MODEL,
                "prompt": text
            }

            for attempt in range(3):
                try:
                    response = await client.post(
                        f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                        json=payload
                    )

                    # ❗ FIX 1: check status BEFORE json()
                    if response.status_code != 200:
                        raise RuntimeError(
                            f"Ollama error {response.status_code}: {response.text}"
                        )

                    data = response.json()

                    if "embedding" not in data:
                        raise RuntimeError(f"Invalid response: {data}")

                    return data["embedding"]

                except Exception as e:
                    logger.warning(
                        f"Embedding retry {attempt+1}/3 failed: {e}"
                    )
                    await asyncio.sleep(1.5)

            raise RuntimeError("Embedding failed after retries")

    # run sequential-safe async tasks
    tasks = [embed_one(t) for t in texts]

    return await asyncio.gather(*tasks)


# ─────────────────────────────
# SINGLE EMBEDDING
# ─────────────────────────────
async def get_single_embedding(text: str) -> List[float]:
    return (await get_embeddings([text]))[0]


# ─────────────────────────────
# CLEANUP (IMPORTANT FOR FASTAPI SHUTDOWN)
# ─────────────────────────────
async def close_http_client():
    global _client
    if _client:
        await _client.aclose()
        _client = None
