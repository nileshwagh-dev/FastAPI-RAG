import os
import uuid
from typing import Optional
from app.services.parser import parse_document, chunk_text
from app.services.embeddings import get_embeddings
from app.core.vector_store import get_or_create_collection, get_admin_collection
from app.core.config import settings
from app.core.database import AsyncSessionLocal
import logging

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
    """
    Full ingestion pipeline:
    1. Parse document
    2. Chunk text
    3. Generate embeddings
    4. Store in team-specific + global ChromaDB collections
    5. Update document status in DB
    """
    from app.core.database import AsyncSessionLocal
    from sqlalchemy import update
    from app.core.database import Document

    try:
        logger.info(f"Ingesting document {document_id} for team {team_name}")

        # Step 1: Parse
        raw_text = parse_document(file_path, file_type)
        if not raw_text.strip():
            raise ValueError("Document has no extractable text")

        # Step 2: Chunk
        chunks = chunk_text(raw_text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        logger.info(f"Document chunked into {len(chunks)} pieces")

        # Step 3: Generate embeddings in batches
        batch_size = 10
        all_embeddings = []
        for i in range(0, len(chunks), batch_size):
            batch = [c["text"] for c in chunks[i:i+batch_size]]
            embeddings = await get_embeddings(batch)
            all_embeddings.extend(embeddings)

        # Step 4: Build ChromaDB records
        ids = [f"{document_id}_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "document_id": document_id,
                "team_id": team_id,
                "team_name": team_name,
                "week_label": week_label or "",
                "month_label": month_label or "",
                "filename": original_filename,
                "uploader": uploader_name,
                "chunk_index": str(c["chunk_index"]),
            }
            for c in chunks
        ]
        documents_text = [c["text"] for c in chunks]

        # Store in team-specific collection
        team_collection = get_or_create_collection(team_id)
        team_collection.add(
            ids=ids,
            embeddings=all_embeddings,
            documents=documents_text,
            metadatas=metadatas
        )

        # Store in global collection for admin cross-team queries
        admin_collection = get_admin_collection()
        admin_collection.add(
            ids=ids,
            embeddings=all_embeddings,
            documents=documents_text,
            metadatas=metadatas
        )

        # Step 5: Update document status
        async with AsyncSessionLocal() as session:
            from sqlalchemy import update
            from app.core.database import Document as DocModel
            await session.execute(
                update(DocModel)
                .where(DocModel.id == document_id)
                .values(status="ready", chunk_count=str(len(chunks)))
            )
            await session.commit()

        logger.info(f"Document {document_id} ingested successfully with {len(chunks)} chunks")
        return len(chunks)

    except Exception as e:
        logger.error(f"Ingestion failed for {document_id}: {e}")
        async with AsyncSessionLocal() as session:
            from sqlalchemy import update
            from app.core.database import Document as DocModel
            await session.execute(
                update(DocModel)
                .where(DocModel.id == document_id)
                .values(status="failed")
            )
            await session.commit()
        raise
