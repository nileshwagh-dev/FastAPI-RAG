from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr
from app.core.database import get_db, User
from app.core.security import verify_password, get_password_hash, create_access_token
from app.api.deps import get_current_user
import uuid

router = APIRouter()


class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    role: str = "member"
    team_id: str | None = None


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    role: str
    team_id: str | None


@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    token = create_access_token({"sub": user.id, "role": user.role, "team_id": user.team_id})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "username": user.username, "role": user.role, "team_id": user.team_id}
    }


@router.post("/register", response_model=UserResponse)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can create users")
    result = await db.execute(select(User).where(User.username == user_data.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(
        id=str(uuid.uuid4()),
        username=user_data.username,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role=user_data.role,
        team_id=user_data.team_id,
    )
    db.add(user)
    await db.commit()
    return UserResponse(id=user.id, username=user.username, email=user.email,
                        role=user.role, team_id=user.team_id)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)):
    return UserResponse(id=current_user.id, username=current_user.username,
                        email=current_user.email, role=current_user.role,
                        team_id=current_user.team_id)
