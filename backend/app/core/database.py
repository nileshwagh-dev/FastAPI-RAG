from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, String, DateTime, Text, ForeignKey, Enum, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.core.config import settings


engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum("admin", "team_lead", "member", name="user_role"), default="member")
    team_id = Column(String, ForeignKey("teams.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    team = relationship("Team", back_populates="members")
    documents = relationship("Document", back_populates="uploader")


class Team(Base):
    __tablename__ = "teams"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    members = relationship("User", back_populates="team")
    documents = relationship("Document", back_populates="team")


class Document(Base):
    __tablename__ = "documents"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    team_id = Column(String, ForeignKey("teams.id"), nullable=False)
    uploaded_by = Column(String, ForeignKey("users.id"), nullable=False)
    week_label = Column(String, nullable=True)   # e.g. "2024-W42"
    month_label = Column(String, nullable=True)  # e.g. "2024-10"
    status = Column(Enum("processing", "ready", "failed", name="doc_status"), default="processing")
    chunk_count = Column(String, default="0")
    created_at = Column(DateTime, default=datetime.utcnow)
    team = relationship("Team", back_populates="documents")
    uploader = relationship("User", back_populates="documents")


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create default admin if not exists
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from app.core.security import get_password_hash
        result = await session.execute(select(User).where(User.username == "admin"))
        if not result.scalar_one_or_none():
            admin = User(
                username="admin",
                email="admin@company.com",
                hashed_password=get_password_hash("admin123"),
                role="admin"
            )
            session.add(admin)
            await session.commit()


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
