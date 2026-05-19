from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import asyncio
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.api import auth, documents, query, teams, admin
from app.core.database import init_db
from app.core.vector_store import init_vector_store

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# LIFESPAN (FIXED)
# ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Initializing database...")

    # ✅ MUST await (VERY IMPORTANT)
    await init_db()

    logger.info("Initializing vector store...")

    # ✅ MUST await (THIS FIXES YOUR NoneType ERROR)
    await init_vector_store()

    logger.info("Application startup complete.")

    yield

    logger.info("Shutting down application...")


# ─────────────────────────────────────────────
# APP
# ─────────────────────────────────────────────
app = FastAPI(
    title="Team --RAG-- System",
    description="Weekly report analysis and intelligent querying for teams",
    version="1.0.0",
    lifespan=lifespan
)


# ─────────────────────────────────────────────
# CORS
# ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])
app.include_router(query.router, prefix="/api/query", tags=["Query"])
app.include_router(teams.router, prefix="/api/teams", tags=["Teams"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])


# ─────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────
@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}

app.mount(
    "/files",
    StaticFiles(directory=settings.UPLOAD_DIR),
    name="files"
)
