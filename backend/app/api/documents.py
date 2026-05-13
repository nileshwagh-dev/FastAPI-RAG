from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from app.core.database import get_db, Document, Team, User
from app.api.deps import require_admin
from app.services.ingestion import ingest_document
from app.core.config import settings
from app.services.rag import query_document_only   # ✅ REQUIRED for new API
from app.api.deps import get_current_user
import os
import uuid
from datetime import datetime
from typing import Optional

router = APIRouter()

ALLOWED_TYPES = {"pdf", "docx", "xlsx", "xls", "txt", "md", "csv"}


# =========================
# 1. UPLOAD DOCUMENT (ADMIN ONLY)
# =========================
@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    team_id: str = Form(...),
    week_label: Optional[str] = Form(None),
    month_label: Optional[str] = Form(None),

    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    # validate team
    result = await db.execute(
        select(Team).where(Team.id == team_id)
    )
    team = result.scalar_one_or_none()

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    # file validation
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""

    if ext not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"File type .{ext} not supported")

    content = await file.read()

    if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")

    # save file
    doc_id = str(uuid.uuid4())

    team_dir = os.path.join(settings.UPLOAD_DIR, team_id)
    os.makedirs(team_dir, exist_ok=True)

    saved_filename = f"{doc_id}.{ext}"
    file_path = os.path.join(team_dir, saved_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    # labels
    now = datetime.utcnow()
    week_label = week_label or now.strftime("%Y-W%V")
    month_label = month_label or now.strftime("%Y-%m")

    # DB insert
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

    # background ingestion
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
        "status": "processing"
    }


# =========================
# 2. LIST DOCUMENTS
# =========================
@router.get("/")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):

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
        }
        for d in docs
    ]


# =========================
# 3. DOCUMENT STATUS
# =========================
@router.get("/{doc_id}/status")
async def document_status(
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
        "chunk_count": getattr(doc, "chunk_count", None)
    }

#---------------team id basis filter o documnets

# =========================
# LIST BY TEAM
# =========================
@router.get("/team/{team_id}")
async def list_documents_by_team(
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
                "id": d.id,  # 🔥 FIXED
                "filename": d.original_filename,
                "file_type": d.file_type,
                "status": d.status,
                "week_label": d.week_label,
                "month_label": d.month_label,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ]}

#--------------------------


class FreeformRequest(BaseModel):
    question: str
    document_id: str




# =========================
# GET DOCUMENT BY ID (NEW)
# =========================
@router.get("/documents/{document_id}")
async def get_document_by_id(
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

    if current_user.role != "admin" and doc.team_id != current_user.team_id:
        raise HTTPException(status_code=403, detail="Access denied")

    return doc


# =========================
# ASK (TEAM-LEVEL)
# =========================


# =========================
# ASK DOCUMENT (NEW RAG)
# =========================
@router.post("/ask-document")
async def ask_document(
    req: FreeformRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Document).where(Document.id == req.document_id)
    )

    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if current_user.role != "admin" and doc.team_id != current_user.team_id:
        raise HTTPException(status_code=403, detail="Access denied")

    return await query_document_only(
        req.question,
        req.document_id,
        current_user.role
    )
