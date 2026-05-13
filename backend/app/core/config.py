from pydantic_settings import BaseSettings
from typing import Optional
import os



class Settings(BaseSettings):
    # App
    APP_NAME: str = "Team RAG System"
    SECRET_KEY: str = "change-this-in-production-very-secret-key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours
    ALGORITHM: str = "HS256"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./team_rag.db"

    # Vector Store (ChromaDB)
    CHROMA_HOST: str = "chromadb"
    CHROMA_PORT: int = 8000
    #CHROMA_PERSIST_DIR: str = "/data/chroma"
    CHROMA_PERSIST_DIR: str = os.path.join(os.getcwd(), "data", "chroma")

    # Ollama
    #OLLAMA_BASE_URL: str = "http://ollama:11434"
    #OLLAMA_BASE_URL: str  = "http://127.0.0.1:11434"
    
    OLLAMA_BASE_URL: str  = "http://172.16.242.27:11434"
    #"http://172.16.242.27:11434"
    #OLLAMA_BASE_URL: str = "http://localhost:11434"
    #OLLAMA_MODEL: str = "mistral:latest"
    #OLLAMA_MODEL: str = "llama3.2:3b"

    OLLAMA_MODEL: str = "phi3:mini"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"

    # File Storage
    #UPLOAD_DIR: str = "/data/uploads"
    UPLOAD_DIR: str = os.path.join(os.getcwd(), "uploads")
    MAX_FILE_SIZE_MB: int = 50

    # RAG
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 150
    TOP_K_RESULTS: int = 8

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    class Config:
        env_file = ".env"


settings = Settings()
