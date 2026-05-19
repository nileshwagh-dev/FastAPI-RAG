import logging
import httpx
import asyncio
from typing import List, Dict, Optional, Tuple, AsyncGenerator

from app.services.embeddings import get_single_embedding
from app.core.vector_store import get_or_create_collection, get_admin_collection
from app.core.config import settings
from app.services.prompts import (
    build_weekly_summary_prompt,
    build_cross_team_prompt,
    build_blocker_tracking_prompt,
    build_goals_progress_prompt,
    build_monthly_rollup_prompt,
    build_freeform_prompt,
)

logger = logging.getLogger(__name__)

# =========================
# GLOBAL HTTP CLIENT (IMPORTANT)
# =========================
_http_client: httpx.AsyncClient | None = None
_lock = asyncio.Lock()


async def get_http_client():
    global _http_client
    if _http_client is None:
        async with _lock:
            if _http_client is None:
                _http_client = httpx.AsyncClient(
                    timeout=httpx.Timeout(120.0, connect=5.0),
                    limits=httpx.Limits(max_connections=50, max_keepalive_connections=20)
                )
    return _http_client


# =========================
# VECTOR RETRIEVAL (OPTIMIZED)
# =========================
async def retrieve_context(
    query: str,
    team_id: Optional[str] = None,
    document_id: Optional[str] = None,
    week_filter: Optional[str] = None,
    month_filter: Optional[str] = None,
    top_k: int = 5,
) -> Tuple[str, List[Dict]]:

    # ⚡ embedding (keep single call)
    query_embedding = await get_single_embedding(query)

    where = {}
    if week_filter:
        where["week_label"] = week_filter
    if month_filter:
        where["month_label"] = month_filter
    if document_id:
        where["document_id"] = document_id

    collection = get_or_create_collection(team_id) if team_id else get_admin_collection()

    try:
        # ⚡ skip count() → expensive in some vector DBs
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
            where=where or None,
        )

    except Exception as e:
        logger.error(f"Vector DB error: {e}")
        return "", []

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    context_parts = []
    sources = []

    for doc, meta, dist in zip(docs, metas, dists):

        # ⚡ stricter filtering reduces LLM load (important latency win)
        if dist > 0.75:
            continue

        context_parts.append(doc)

        sources.append({
            "team": meta.get("team_name"),
            "week": meta.get("week_label"),
            "month": meta.get("month_label"),
            "filename": meta.get("filename"),
            "score": round(1 - dist, 3),
        })

    return "\n\n".join(context_parts), sources


# =========================
# LLM CALL (REUSED CLIENT)
# =========================
async def get_llm_response(messages):
    client = await get_http_client()

    url = f"{settings.OLLAMA_BASE_URL}/api/chat"

    payload = {
        "model": "llama3:latest",
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_ctx": 2048   # reduce context load
        }
    }

    try:
        response = await client.post(
            url,
            json=payload,
            timeout=httpx.Timeout(180.0, connect=10.0)
        )

        if response.status_code != 200:
            return f"LLM error: {response.text[:200]}"

        data = response.json()
        return data.get("message", {}).get("content", "")

    except httpx.ReadTimeout:
        return "LLM timeout (model too slow or overloaded)"
    except Exception as e:
        return f"LLM failed: {str(e)}"
# =========================
# FREEFORM (FAST PATH)
# =========================
async def query_freeform(
    question: str,
    team_id: Optional[str],
    user_role: str,
    team_name: str = ""
) -> Dict:

    context, sources = await retrieve_context(
        question,
        team_id=team_id,
        top_k=4   # ⚡ reduced tokens = faster LLM
    )

    if not context:
        return {"answer": "No relevant information found.", "sources": []}

    messages = build_freeform_prompt(
        context,
        question,
        user_role,
        team_name
    )

    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


# =========================
# WEEKLY SUMMARY
# =========================
async def query_weekly_summary(team_id: str, team_name: str, week: str) -> Dict:

    context, sources = await retrieve_context(
        f"weekly report {team_name} {week}",
        team_id=team_id,
        week_filter=week,
        top_k=5
    )

    if not context:
        return {"answer": "No reports found.", "sources": []}

    answer = await get_llm_response(
        build_weekly_summary_prompt(context, team_name, week)
    )

    return {"answer": answer, "sources": sources}


# =========================
# CROSS TEAM
# =========================
async def query_cross_team(team_ids: List[str], team_names: List[str], week: str) -> Dict:

    context, sources = await retrieve_context(
        f"team comparison {week}",
        week_filter=week,
        top_k=8
    )

    if not context:
        return {"answer": "No reports found.", "sources": []}

    answer = await get_llm_response(
        build_cross_team_prompt(context, team_names, week)
    )

    return {"answer": answer, "sources": sources}


# =========================
# BLOCKERS
# =========================
async def query_blockers(team_id: str, team_name: str, week: str) -> Dict:

    context, sources = await retrieve_context(
        "blockers risks issues",
        team_id=team_id,
        week_filter=week,
        top_k=5
    )

    if not context:
        return {"answer": "No blockers found.", "sources": []}

    answer = await get_llm_response(
        build_blocker_tracking_prompt(context, team_name)
    )

    return {"answer": answer, "sources": sources}


# =========================
# GOALS
# =========================
async def query_goals_progress(team_id: str, team_name: str, period: str) -> Dict:

    context, sources = await retrieve_context(
        f"goals progress {team_name}",
        team_id=team_id,
        top_k=5
    )

    if not context:
        return {"answer": "No goals data found.", "sources": []}

    answer = await get_llm_response(
        build_goals_progress_prompt(context, team_name, period)
    )

    return {"answer": answer, "sources": sources}


# =========================
# MONTHLY
# =========================
async def query_monthly_rollup(team_id: str, team_names: List[str], month: str) -> Dict:

    context, sources = await retrieve_context(
        f"monthly summary {month}",
        team_id=team_id,
        month_filter=month,
        top_k=8
    )

    if not context:
        return {"answer": "No data found.", "sources": []}

    answer = await get_llm_response(
        build_monthly_rollup_prompt(context, team_names, month)
    )

    return {"answer": answer, "sources": sources}


# =========================
# DOCUMENT ONLY
# =========================
async def query_document_only(
    question: str,
    document_id: str,
    user_role: str
) -> Dict:

    context, sources = await retrieve_context(
        question,
        document_id=document_id,
        top_k=5
    )

    if not context:
        return {"answer": "No relevant information found in this document.", "sources": []}

    answer = await get_llm_response(
        build_freeform_prompt(context, question, user_role, "")
    )

    return {"answer": answer, "sources": sources}
