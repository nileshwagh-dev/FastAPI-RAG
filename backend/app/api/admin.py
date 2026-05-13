from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db, Team, User, Document
from app.api.deps import require_admin

router = APIRouter()


@router.get("/stats")
async def admin_stats(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    team_count = (await db.execute(select(func.count(Team.id)))).scalar()
    user_count = (await db.execute(select(func.count(User.id)))).scalar()
    doc_count = (await db.execute(select(func.count(Document.id)))).scalar()
    ready_docs = (await db.execute(
        select(func.count(Document.id)).where(Document.status == "ready")
    )).scalar()

    # Docs per team
    result = await db.execute(
        select(Team.name, func.count(Document.id))
        .join(Document, Document.team_id == Team.id, isouter=True)
        .group_by(Team.id)
    )
    team_doc_counts = [{"team": r[0], "docs": r[1]} for r in result.all()]

    return {
        "total_teams": team_count,
        "total_users": user_count,
        "total_documents": doc_count,
        "ready_documents": ready_docs,
        "team_document_counts": team_doc_counts,
    }


@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(User))
    users = result.scalars().all()
    return [
        {"id": u.id, "username": u.username, "email": u.email,
         "role": u.role, "team_id": u.team_id, "is_active": u.is_active}
        for u in users
    ]
