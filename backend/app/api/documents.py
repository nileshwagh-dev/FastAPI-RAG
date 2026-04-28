from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db, Document, Team, User
from app.api.deps import get_current_user, require_team_lead_or_admin
from app.services.ingestion import ingest_document
from app.core.config import settings
import os, uuid, shutil
from datetime import datetime
from typing import Optional

router = APIRouter()

ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.ms-excel": "xls",
    "text/plain": "txt",
    "text/markdown": "md",
}


@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    week_label: Optional[str] = Form(None),
    month_label: Optional[str] = Form(None),
    team_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_team_lead_or_admin),
):
    # Determine team
    effective_team_id = team_id or current_user.team_id
    if not effective_team_id:
        raise HTTPException(status_code=400, detail="Team ID required")

    # Admins can upload for any team; leads only for their own
    if current_user.role != "admin" and current_user.team_id != effective_team_id:
        raise HTTPException(status_code=403, detail="Cannot upload for another team")

    # Check team exists
    result = await db.execute(select(Team).where(Team.id == effective_team_id))
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    # Validate file type by extension
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ["pdf", "docx", "xlsx", "xls", "txt", "md"]:
        raise HTTPException(status_code=400, detail=f"File type .{ext} not supported")

    # Size check
    content = await file.read()
    if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB}MB limit")

    # Save file
    doc_id = str(uuid.uuid4())
    team_dir = os.path.join(settings.UPLOAD_DIR, effective_team_id)
    os.makedirs(team_dir, exist_ok=True)
    saved_filename = f"{doc_id}.{ext}"
    file_path = os.path.join(team_dir, saved_filename)
    with open(file_path, "wb") as f:
        f.write(content)

    # Auto-generate labels if not provided
    now = datetime.utcnow()
    if not week_label:
        week_label = now.strftime("%Y-W%V")
    if not month_label:
        month_label = now.strftime("%Y-%m")

    # Create DB record
    doc = Document(
        id=doc_id,
        filename=saved_filename,
        original_filename=file.filename,
        file_type=ext,
        file_path=file_path,
        team_id=effective_team_id,
        uploaded_by=current_user.id,
        week_label=week_label,
        month_label=month_label,
        status="processing",
    )
    db.add(doc)
    await db.commit()

    # Queue ingestion as background task
    background_tasks.add_task(
        ingest_document,
        document_id=doc_id,
        file_path=file_path,
        file_type=ext,
        team_id=effective_team_id,
        team_name=team.name,
        week_label=week_label,
        month_label=month_label,
        uploader_name=current_user.username,
        original_filename=file.filename,
    )

    return {
        "document_id": doc_id,
        "filename": file.filename,
        "status": "processing",
        "week_label": week_label,
        "month_label": month_label,
        "message": "Document uploaded and being processed"
    }


@router.get("/")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "admin":
        result = await db.execute(select(Document).order_by(Document.created_at.desc()))
    else:
        result = await db.execute(
            select(Document)
            .where(Document.team_id == current_user.team_id)
            .order_by(Document.created_at.desc())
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
            "chunk_count": d.chunk_count,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.get("/{doc_id}/status")
async def document_status(doc_id: str, db: AsyncSession = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role != "admin" and doc.team_id != current_user.team_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return {"id": doc.id, "status": doc.status, "chunk_count": doc.chunk_count}
