import logging
from sqlalchemy import update

from app.core.database import AsyncSessionLocal, Document as DocModel
from app.core.vector_store import get_or_create_collection, get_admin_collection
from app.services.parser import parse_document, chunk_text
from app.services.embeddings import get_embeddings
from app.core.config import settings

logger = logging.getLogger(__name__)


async def ingest_document(
    document_id: str,
    file_path: str,
    file_type: str,
    team_id: str,
    team_name: str,
    week_label: str,
    month_label: str,
    uploader_name: str,
    original_filename: str,
):
    try:
        logger.info(f"🚀 START INGEST: {document_id}")

        # ─────────────────────────────
        # 1. PARSE
        # ─────────────────────────────
        raw_text = parse_document(file_path, file_type)

        logger.info(f"[PARSE] chars extracted: {len(raw_text) if raw_text else 0}")

        if not raw_text or not raw_text.strip():
            raise ValueError("Empty document text")

        # ─────────────────────────────
        # 2. CHUNK
        # ─────────────────────────────
        chunks = chunk_text(
            raw_text,
            settings.CHUNK_SIZE,
            settings.CHUNK_OVERLAP
        )

        logger.info(f"[CHUNK] total chunks: {len(chunks)}")

        texts = []
        for c in chunks:
            if isinstance(c, dict):
                texts.append(c.get("text", ""))
            else:
                texts.append(str(c))

        logger.info(f"[TEXT] cleaned chunks: {len(texts)}")
        logger.info(f"[TEXT SAMPLE] {texts[0][:200] if texts else 'EMPTY'}")

        # ─────────────────────────────
        # 3. EMBEDDINGS
        # ─────────────────────────────
        logger.info("[EMBEDDING] generating embeddings...")

        embeddings = await get_embeddings(texts)

        logger.info(f"[EMBEDDING] vectors generated: {len(embeddings)}")
        logger.info(f"[EMBEDDING SHAPE] {len(embeddings[0]) if embeddings else 0}")

        if len(embeddings) != len(texts):
            raise ValueError("Embedding mismatch detected")

        # ─────────────────────────────
        # 4. PREPARE DATA
        # ─────────────────────────────
        ids = [f"{document_id}_{i}" for i in range(len(texts))]

        metadatas = [
            {
                "document_id": document_id,
                "team_id": team_id,
                "filename": original_filename,
                "chunk_index": i
            }
            for i in range(len(texts))
        ]

        # ─────────────────────────────
        # 5. CHROMA - TEAM COLLECTION
        # ─────────────────────────────
        logger.info("[CHROMA] inserting into team collection...")

        team_collection = get_or_create_collection(team_id)

        team_collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        logger.info("[CHROMA] team insert completed")
        logger.info(f"[CHROMA COUNT CHECK - TEAM]: {team_collection.count()}")

        # ─────────────────────────────
        # 6. CHROMA - ADMIN COLLECTION
        # ─────────────────────────────
        logger.info("[CHROMA] inserting into admin collection...")

        admin_collection = get_admin_collection()

        admin_collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        logger.info("[CHROMA] admin insert completed")

        # ─────────────────────────────
        # 7. DB UPDATE
        # ─────────────────────────────
        logger.info("[DB] updating status to READY")

        async with AsyncSessionLocal() as session:
            await session.execute(
                update(DocModel)
                .where(DocModel.id == document_id)
                .values(
                    status="ready",
                    chunk_count=len(texts)
                )
            )
            await session.commit()

        # ─────────────────────────────
        # 8. SUCCESS
        # ─────────────────────────────
        logger.info(f"✅ INGEST SUCCESS: {document_id}")
        return len(texts)

    except Exception as e:
        logger.error(f"❌ INGEST FAILED: {document_id} -> {e}")

        async with AsyncSessionLocal() as session:
            await session.execute(
                update(DocModel)
                .where(DocModel.id == document_id)
                .values(status="failed")
            )
            await session.commit()

        raise



    