import httpx
from typing import List, Dict, Optional, AsyncGenerator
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
import logging

logger = logging.getLogger(__name__)


async def retrieve_context(
    query: str,
    team_id: Optional[str] = None,  # None = admin (all teams)
    week_filter: Optional[str] = None,
    month_filter: Optional[str] = None,
    top_k: int = None,
) -> tuple[str, List[Dict]]:
    """Retrieve relevant chunks from vector store."""
    top_k = top_k or settings.TOP_K_RESULTS

    query_embedding = await get_single_embedding(query)

    # Build where clause for filters
    where = {}
    if week_filter:
        where["week_label"] = week_filter
    if month_filter:
        where["month_label"] = month_filter

    # Use team collection or admin collection
    if team_id:
        collection = get_or_create_collection(team_id)
    else:
        collection = get_admin_collection()

    try:
        query_params = {
            "query_embeddings": [query_embedding],
            "n_results": min(top_k, collection.count() or 1),
            "include": ["documents", "metadatas", "distances"]
        }
        if where:
            query_params["where"] = where

        results = collection.query(**query_params)
    except Exception as e:
        logger.error(f"Vector query failed: {e}")
        return "", []

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    # Build context string with source attribution
    context_parts = []
    sources = []
    for doc, meta, dist in zip(documents, metadatas, distances):
        source_header = f"[Team: {meta.get('team_name', 'Unknown')} | Week: {meta.get('week_label', 'N/A')} | File: {meta.get('filename', 'N/A')}]"
        context_parts.append(f"{source_header}\n{doc}")
        sources.append({
            "team": meta.get("team_name"),
            "week": meta.get("week_label"),
            "month": meta.get("month_label"),
            "filename": meta.get("filename"),
            "relevance_score": round(1 - dist, 3),
        })

    context = "\n\n---\n\n".join(context_parts)
    return context, sources


async def stream_llm_response(messages: List[Dict]) -> AsyncGenerator[str, None]:
    """Stream response from Ollama."""
    async with httpx.AsyncClient(timeout=180.0) as client:
        async with client.stream(
            "POST",
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": settings.OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": 0.1,   # Low temp for factual accuracy
                    "top_p": 0.9,
                    "num_ctx": 4096,
                }
            }
        ) as response:
            async for line in response.aiter_lines():
                if line:
                    import json
                    try:
                        data = json.loads(line)
                        if "message" in data and "content" in data["message"]:
                            yield data["message"]["content"]
                        if data.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue


async def get_llm_response(messages: List[Dict]) -> str:
    """Non-streaming response from Ollama."""
    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": settings.OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "num_ctx": 4096,
                }
            }
        )
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"]


# --- High-level query functions ---

async def query_weekly_summary(team_id: str, team_name: str, week: str) -> Dict:
    query = f"weekly report summary accomplishments progress {team_name} {week}"
    context, sources = await retrieve_context(query, team_id=team_id, week_filter=week)
    if not context:
        return {"answer": "No reports found for this team and week.", "sources": []}
    messages = build_weekly_summary_prompt(context, team_name, week)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}


async def query_cross_team(admin_team_ids: List[str], team_names: List[str], week: str) -> Dict:
    query = f"team progress work completed {week} comparison"
    context, sources = await retrieve_context(query, team_id=None, week_filter=week, top_k=20)
    if not context:
        return {"answer": "No reports found for the specified week.", "sources": []}
    messages = build_cross_team_prompt(context, team_names, week)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}


async def query_blockers(team_id: Optional[str], team_name: str, week: Optional[str]) -> Dict:
    query = "blockers risks impediments dependencies delayed issues problems"
    context, sources = await retrieve_context(query, team_id=team_id, week_filter=week, top_k=12)
    if not context:
        return {"answer": "No blocker information found.", "sources": []}
    scope = f"{team_name}" if team_name else "all teams"
    messages = build_blocker_tracking_prompt(context, scope)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}


async def query_goals_progress(team_id: str, team_name: str, period: str) -> Dict:
    query = f"goals targets milestones progress metrics KPIs {team_name}"
    context, sources = await retrieve_context(query, team_id=team_id, top_k=12)
    if not context:
        return {"answer": "No goal information found for this team.", "sources": []}
    messages = build_goals_progress_prompt(context, team_name, period)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}


async def query_monthly_rollup(team_id: Optional[str], team_names: List[str], month: str) -> Dict:
    query = f"monthly summary achievements progress {month}"
    context, sources = await retrieve_context(query, team_id=team_id, month_filter=month, top_k=25)
    if not context:
        return {"answer": f"No reports found for {month}.", "sources": []}
    messages = build_monthly_rollup_prompt(context, team_names, month)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}


async def query_freeform(question: str, team_id: Optional[str], user_role: str, team_name: str = "") -> Dict:
    context, sources = await retrieve_context(question, team_id=team_id, top_k=10)
    if not context:
        return {"answer": "No relevant information found in the reports.", "sources": []}
    messages = build_freeform_prompt(context, question, user_role, team_name)
    answer = await get_llm_response(messages)
    return {"answer": answer, "sources": sources}
