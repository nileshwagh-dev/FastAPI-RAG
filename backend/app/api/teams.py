from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db, Team, User, Document
from app.api.deps import get_current_user, require_admin
import uuid

router = APIRouter()


class TeamCreate(BaseModel):
    name: str
    description: Optional[str] = None


# =========================
# CREATE TEAM
# =========================
@router.post("/")
async def create_team(
    data: TeamCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(select(Team).where(Team.name == data.name))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Team name already exists")

    team = Team(
        id=str(uuid.uuid4()),
        name=data.name,
        description=data.description
    )

    db.add(team)
    await db.commit()

    return {
        "id": team.id,
        "name": team.name,
        "description": team.description
    }


# =========================
# LIST TEAMS
# =========================
@router.get("/")
async def list_teams(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Team))
    teams = result.scalars().all()

    return [
        {
            "id": t.id,
            "name": t.name,
            "description": t.description
        }
        for t in teams
    ]


# =========================
# GET TEAM (WITH DOC IDS ADDED)
# =========================
@router.get("/{team_id}")
async def get_team(
    team_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # access control
    if current_user.role != "admin" and current_user.team_id != team_id:
        raise HTTPException(status_code=403, detail="Access denied")

    # get team
    result = await db.execute(
        select(Team).where(Team.id == team_id)
    )
    team = result.scalar_one_or_none()

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    # member count
    mem_result = await db.execute(
        select(func.count(User.id)).where(User.team_id == team_id)
    )
    member_count = mem_result.scalar()

    # document count
    doc_result = await db.execute(
        select(func.count(Document.id)).where(Document.team_id == team_id)
    )
    doc_count = doc_result.scalar()

    # =========================
    # NEW: document IDs list
    # =========================
    doc_id_result = await db.execute(
        select(Document.id).where(Document.team_id == team_id)
    )
    doc_ids = [row[0] for row in doc_id_result.all()]

    return {
        "id": team.id,
        "name": team.name,
        "description": team.description,
        "member_count": member_count,
        "document_count": doc_count,
        "doc_ids": doc_ids
    }
