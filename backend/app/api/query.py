from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
from app.core.database import get_db, Team, User
from app.api.deps import get_current_user
from app.services.rag import (
    query_weekly_summary,
    query_cross_team,
    query_blockers,
    query_goals_progress,
    query_monthly_rollup,
    query_freeform,
)

router = APIRouter()


class WeeklySummaryRequest(BaseModel):
    team_id: Optional[str] = None
    week_label: str  # e.g. "2024-W42"


class CrossTeamRequest(BaseModel):
    team_ids: Optional[List[str]] = None  # None = all teams (admin only)
    week_label: str


class BlockerRequest(BaseModel):
    team_id: Optional[str] = None
    week_label: Optional[str] = None


class GoalsRequest(BaseModel):
    team_id: Optional[str] = None
    period: str  # e.g. "Q3 2024" or "2024-W42"


class MonthlyRequest(BaseModel):
    team_ids: Optional[List[str]] = None
    month_label: str  # e.g. "2024-10"


class FreeformRequest(BaseModel):
    question: str
    team_id: Optional[str] = None  # None = all teams for admin


async def _resolve_team(team_id: str, db: AsyncSession):
    result = await db.execute(select(Team).where(Team.id == team_id))
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(status_code=404, detail=f"Team {team_id} not found")
    return team


@router.post("/weekly-summary")
async def weekly_summary(
    req: WeeklySummaryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team_id = req.team_id or current_user.team_id
    if not team_id:
        raise HTTPException(status_code=400, detail="Team ID required")
    if current_user.role != "admin" and current_user.team_id != team_id:
        raise HTTPException(status_code=403, detail="Access denied")
    team = await _resolve_team(team_id, db)
    return await query_weekly_summary(team_id, team.name, req.week_label)


@router.post("/cross-team")
async def cross_team_comparison(
    req: CrossTeamRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required for cross-team queries")

    if req.team_ids:
        teams = []
        for tid in req.team_ids:
            teams.append(await _resolve_team(tid, db))
        team_names = [t.name for t in teams]
        team_ids = [t.id for t in teams]
    else:
        result = await db.execute(select(Team))
        teams = result.scalars().all()
        team_names = [t.name for t in teams]
        team_ids = [t.id for t in teams]

    return await query_cross_team(team_ids, team_names, req.week_label)


@router.post("/blockers")
async def blocker_tracking(
    req: BlockerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team_id = None
    team_name = "all teams"

    if current_user.role != "admin":
        team_id = current_user.team_id
        team = await _resolve_team(team_id, db)
        team_name = team.name
    elif req.team_id:
        team_id = req.team_id
        team = await _resolve_team(team_id, db)
        team_name = team.name

    return await query_blockers(team_id, team_name, req.week_label)


@router.post("/goals-progress")
async def goals_progress(
    req: GoalsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team_id = req.team_id or current_user.team_id
    if not team_id:
        raise HTTPException(status_code=400, detail="Team ID required")
    if current_user.role != "admin" and current_user.team_id != team_id:
        raise HTTPException(status_code=403, detail="Access denied")
    team = await _resolve_team(team_id, db)
    return await query_goals_progress(team_id, team.name, req.period)


@router.post("/monthly-rollup")
async def monthly_rollup(
    req: MonthlyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team_id = None
    team_names = []

    if current_user.role != "admin":
        team_id = current_user.team_id
        if team_id:
            team = await _resolve_team(team_id, db)
            team_names = [team.name]
    else:
        if req.team_ids:
            for tid in req.team_ids:
                team = await _resolve_team(tid, db)
                team_names.append(team.name)
        else:
            result = await db.execute(select(Team))
            teams = result.scalars().all()
            team_names = [t.name for t in teams]

    return await query_monthly_rollup(team_id, team_names, req.month_label)


@router.post("/ask")
async def freeform_query(
    req: FreeformRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team_id = None
    team_name = ""

    if current_user.role != "admin":
        team_id = current_user.team_id
        if team_id:
            team = await _resolve_team(team_id, db)
            team_name = team.name
    elif req.team_id:
        team_id = req.team_id
        team = await _resolve_team(team_id, db)
        team_name = team.name

    return await query_freeform(req.question, team_id, current_user.role, team_name)
