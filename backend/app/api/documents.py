from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
    BackgroundTasks,
    Request,
)

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.core.database import get_db, Document, Team, User
from app.api.deps import require_admin, get_current_user
from app.services.ingestion import ingest_document
from app.services.rag import query_document_only
from app.core.config import settings

import os
import uuid
import time
import logging
from datetime import datetime
from typing import Optional

router = APIRouter()

# =====================================================
# 🔥 RAG LOG FILE SETUP
# =====================================================
rag_logger = logging.getLogger("rag_logger")
rag_logger.setLevel(logging.INFO)

if not rag_logger.handlers:
    handler = logging.FileHandler("rag.log")
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )
    handler.setFormatter(formatter)
    rag_logger.addHandler(handler)


ALLOWED_TYPES = {"pdf", "docx", "xlsx", "xls", "txt", "md", "csv"}


# =====================================================
# 1. UPLOAD DOCUMENT
# =====================================================
@router.post("/upload")
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    team_id: str = Form(...),
    week_label: Optional[str] = Form(None),
    month_label: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    root_url = str(request.base_url).rstrip("/")

    result = await db.execute(select(Team).where(Team.id == team_id))
    team = result.scalar_one_or_none()

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""

    if ext not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    content = await file.read()

    if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")

    doc_id = str(uuid.uuid4())

    team_dir = os.path.join(settings.UPLOAD_DIR, team_id)
    os.makedirs(team_dir, exist_ok=True)

    saved_filename = f"{doc_id}.{ext}"
    file_path = os.path.join(team_dir, saved_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    file_url = f"{root_url}/files/{team_id}/{saved_filename}"

    now = datetime.utcnow()
    week_label = week_label or now.strftime("%Y-W%V")
    month_label = month_label or now.strftime("%Y-%m")

    doc = Document(
        id=doc_id,
        filename=saved_filename,
        original_filename=file.filename,
        file_type=ext,
        file_path=file_path,
        team_id=team_id,
        uploaded_by=current_user.id,
        week_label=week_label,
        month_label=month_label,
        status="processing",
    )

    db.add(doc)
    await db.commit()

    background_tasks.add_task(
        ingest_document,
        document_id=doc_id,
        file_path=file_path,
        file_type=ext,
        team_id=team_id,
        team_name=team.name,
        week_label=week_label,
        month_label=month_label,
        uploader_name=current_user.username,
        original_filename=file.filename,
    )

    return {
        "document_id": doc_id,
        "team_id": team_id,
        "filename": file.filename,
        "file_url": file_url,
        "status": "processing"
    }


# =====================================================
# 2. LIST DOCUMENTS
# =====================================================
@router.get("/")
async def list_documents(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    root_url = str(request.base_url).rstrip("/")

    result = await db.execute(
        select(Document).order_by(Document.created_at.desc())
    )

    docs = result.scalars().all()

    return [
        {
            "id": d.id,
            "filename": d.original_filename,
            "team_id": d.team_id,
            "week_label": d.week_label,
            "month_label": d.month_label,
            "status": d.status,
            "created_at": d.created_at.isoformat(),
            "file_url": f"{root_url}/files/{d.team_id}/{d.filename}",
        }
        for d in docs
    ]


# =====================================================
# 3. DOCUMENT STATUS
# =====================================================
@router.get("/{doc_id}/status")
async def document_status(
    request: Request,
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    result = await db.execute(
        select(Document).where(Document.id == doc_id)
    )

    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    return {
        "id": doc.id,
        "status": doc.status,
        "chunk_count": getattr(doc, "chunk_count", None),
    }


# =====================================================
# 4. LIST BY TEAM
# =====================================================
@router.get("/team/{team_id}")
async def list_documents_by_team(
    request: Request,
    team_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Document)
        .where(Document.team_id == team_id)
        .order_by(Document.created_at.desc())
    )

    docs = result.scalars().all()

    return {
        "team_id": team_id,
        "count": len(docs),
        "documents": [
            {
                "id": d.id,
                "filename": d.original_filename,
                "status": d.status,
                "week_label": d.week_label,
                "month_label": d.month_label,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ]
    }


# =====================================================
# 5. GET DOCUMENT BY ID
# =====================================================
@router.get("/documents/{document_id}")
async def get_document_by_id(
    request: Request,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Permission check
    if current_user.role != "admin" and doc.team_id != current_user.team_id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Base URL for file access
    root_url = str(request.base_url).rstrip("/")

    return {
        "id": doc.id,
        "filename": doc.original_filename,
        "file_type": doc.file_type,
        "status": doc.status,
        "team_id": doc.team_id,
        "week_label": doc.week_label,
        "month_label": doc.month_label,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_url": f"{root_url}/files/{doc.team_id}/{doc.filename}",
    }

# =====================================================
# 6. ASK DOCUMENT (FULL RAG TRACE + rag.log)
# =====================================================
class FreeformRequest(BaseModel):
    question: str
    document_id: str


@router.post("/ask-document")
async def ask_document(
    req: FreeformRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    request_id = str(uuid.uuid4())
    start = time.time()

    rag_logger.info(f"START | request_id={request_id} | doc={req.document_id}")

    # DB FETCH
    t1 = time.time()

    result = await db.execute(
        select(Document).where(Document.id == req.document_id)
    )

    doc = result.scalar_one_or_none()

    rag_logger.info(
        f"DB_FETCH_DONE | request_id={request_id} | time={time.time()-t1:.4f}s"
    )

    if not doc:
        rag_logger.warning(f"NOT_FOUND | request_id={request_id}")
        raise HTTPException(status_code=404, detail="Document not found")

    if current_user.role != "admin" and doc.team_id != current_user.team_id:
        rag_logger.warning(f"ACCESS_DENIED | request_id={request_id}")
        raise HTTPException(status_code=403, detail="Access denied")

    # RAG CALL
    t2 = time.time()

    rag_logger.info(f"RAG_START | request_id={request_id}")

    response = await query_document_only(
        req.question,
        req.document_id,
        current_user.role
    )

    rag_logger.info(
        f"RAG_DONE | request_id={request_id} | time={time.time()-t2:.4f}s"
    )

    # TOTAL
    rag_logger.info(
        f"END | request_id={request_id} | total={time.time()-start:.4f}s"
    )

    return response


# =====================================================
# 7. DELETE DOCUMENT
# =====================================================
@router.delete("/documents/{document_id}")
async def delete_document(
    request: Request,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    await db.delete(doc)
    await db.commit()

    return {"message": "deleted", "document_id": document_id}
