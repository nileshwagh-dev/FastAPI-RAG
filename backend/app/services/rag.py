import httpx
import json
import logging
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

logger = logging.getLogger(__name__)


# ----------------------------
# VECTOR RETRIEVAL
# ----------------------------
async def retrieve_context(
    query: str,
    team_id: Optional[str] = None,
    document_id: Optional[str] = None,   # ✅ ADD THIS
    week_filter: Optional[str] = None,
    month_filter: Optional[str] = None,
    top_k: int = None,
) -> tuple[str, List[Dict]]:

    top_k = top_k or settings.TOP_K_RESULTS

    query_embedding = await get_single_embedding(query)

    where = {}
    if week_filter:
        where["week_label"] = week_filter
    if month_filter:
        where["month_label"] = month_filter
    if document_id:
        where["document_id"] = document_id   # 🔥 KEY CHANGE 

    collection = (
        get_or_create_collection(team_id)
        if team_id
        else get_admin_collection()
    )

    try:
        count = collection.count()

        if count == 0:
            logger.warning("⚠️ Collection is empty")
            return "", []

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
            where=where if where else None,
        )

    except Exception as e:
        logger.error(f"Vector DB query failed: {e}")
        return "", []

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    context_parts = []
    sources = []

    for doc, meta, dist in zip(documents, metadatas, distances):

        # 🔴 skip bad matches (very important)
        if dist > 0.8:
            continue

        header = (
            f"[Team: {meta.get('team_name', 'Unknown')} | "
            f"Week: {meta.get('week_label', 'N/A')} | "
            f"File: {meta.get('filename', 'N/A')}]"
        )

        context_parts.append(f"{header}\n{doc}")

        sources.append({
            "team": meta.get("team_name"),
            "week": meta.get("week_label"),
            "month": meta.get("month_label"),
            "filename": meta.get("filename"),
            "relevance_score": round(1 - dist, 3),
        })

    if not context_parts:
        logger.warning("⚠️ No relevant chunks after filtering")
        return "", []

    return "\n\n---\n\n".join(context_parts), sources


# ----------------------------
# OLLAMA STREAMING
# ----------------------------
async def stream_llm_response(messages: List[Dict]) -> AsyncGenerator[str, None]:
    logger.info("Streaming request to Ollama")

    async with httpx.AsyncClient(timeout=600.0) as client:
        async with client.stream(
            "POST",
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": settings.OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
            },
        ) as response:

            async for line in response.aiter_lines():
                if not line:
                    continue

                try:
                    data = json.loads(line)

                    if "message" in data:
                        yield data["message"]["content"]

                    if data.get("done"):
                        break

                except json.JSONDecodeError:
                    continue


# ----------------------------
# OLLAMA NON-STREAMING
# ----------------------------
async def get_llm_response(messages: List[Dict]) -> str:
    logger.info("Calling Ollama API")

    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                },
            )

        logger.info(f"Ollama status: {response.status_code}")

        if response.status_code >= 400:
            logger.error(f"Ollama error: {response.text}")
            return "LLM error occurred."

        data = response.json()

        return data.get("message", {}).get("content", "No response from model.")

    except httpx.ReadTimeout:
        logger.error("⏱️ Ollama timeout")
        return "Model took too long to respond. Try again."

    except Exception as e:
        logger.error(f"Ollama error: {e}")
        return "Error connecting to model."


# ----------------------------
# RAG QUERIES
# ----------------------------
async def query_freeform(
    question: str,
    team_id: Optional[str],
    user_role: str,
    team_name: str = ""
) -> Dict:

    logger.info(f"Query: {question}")

    context, sources = await retrieve_context(
        question,
        team_id=team_id,
        top_k=5   # 🔥 reduced for speed
    )

    logger.info(f"Retrieved {len(sources)} sources")

    if not context:
        return {
            "answer": "No relevant information found.",
            "sources": []
        }

    messages = build_freeform_prompt(
        context,
        question,
        user_role,
        team_name
    )

    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


async def query_weekly_summary(team_id: str, team_name: str, week: str) -> Dict:
    query = f"weekly report summary {team_name} {week}"

    context, sources = await retrieve_context(
        query,
        team_id=team_id,
        week_filter=week
    )

    if not context:
        return {"answer": "No reports found.", "sources": []}

    messages = build_weekly_summary_prompt(context, team_name, week)
    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


async def query_cross_team(team_ids: List[str], team_names: List[str], week: str) -> Dict:
    query = f"team comparison {week}"

    context, sources = await retrieve_context(
        query,
        team_id=None,
        week_filter=week,
        top_k=10
    )

    if not context:
        return {"answer": "No reports found.", "sources": []}

    messages = build_cross_team_prompt(context, team_names, week)
    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


async def query_blockers(team_id: Optional[str], team_name: str, week: Optional[str]) -> Dict:
    query = "blockers risks issues"

    context, sources = await retrieve_context(
        query,
        team_id=team_id,
        week_filter=week,
        top_k=6
    )

    if not context:
        return {"answer": "No blockers found.", "sources": []}

    messages = build_blocker_tracking_prompt(context, team_name)
    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


async def query_goals_progress(team_id: str, team_name: str, period: str) -> Dict:
    query = f"goals progress {team_name}"

    context, sources = await retrieve_context(
        query,
        team_id=team_id,
        top_k=6
    )

    if not context:
        return {"answer": "No goals data found.", "sources": []}

    messages = build_goals_progress_prompt(context, team_name, period)
    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}


async def query_monthly_rollup(team_id: Optional[str], team_names: List[str], month: str) -> Dict:
    query = f"monthly summary {month}"

    context, sources = await retrieve_context(
        query,
        team_id=team_id,
        month_filter=month,
        top_k=10
    )

    if not context:
        return {"answer": "No data found.", "sources": []}

    messages = build_monthly_rollup_prompt(context, team_names, month)
    answer = await get_llm_response(messages)

    return {"answer": answer, "sources": sources}

#--------------------------->

async def query_document_only(
    question: str,
    document_id: str,
    user_role: str
) -> Dict:

    logger.info(f"Document RAG query: {document_id}")

    context, sources = await retrieve_context(
        query=question,
        team_id=None,
        document_id=document_id,   # 🔥 CRITICAL
        top_k=5
    )

    if not context:
        return {
            "answer": "No relevant information found in this document.",
            "sources": []
        }

    messages = build_freeform_prompt(
        context,
        question,
        user_role,
        ""
    )

    answer = await get_llm_response(messages)

    return {
        "answer": answer,
        "sources": sources
    }
