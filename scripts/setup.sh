#!/usr/bin/env bash
set -e

# ─── Colors ───────────────────────────────────────────────────────────────────
GREEN='\033[0;32m'; BLUE='\033[0;34m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════╗"
echo "║       TeamIntel RAG — Setup           ║"
echo "╚═══════════════════════════════════════╝"
echo -e "${NC}"

# ─── 1. Check Docker ──────────────────────────────────────────────────────────
echo -e "${BLUE}[1/6]${NC} Checking Docker..."
if ! command -v docker &>/dev/null; then
  echo -e "${RED}✗ Docker not found. Install from https://docs.docker.com/get-docker/${NC}"; exit 1
fi
if ! command -v docker compose &>/dev/null && ! docker compose version &>/dev/null 2>&1; then
  echo -e "${RED}✗ Docker Compose not found. Install Docker Desktop or Compose plugin.${NC}"; exit 1
fi
echo -e "${GREEN}✓ Docker OK${NC}"

# ─── 2. Create .env ───────────────────────────────────────────────────────────
echo -e "${BLUE}[2/6]${NC} Setting up environment..."
if [ ! -f .env ]; then
  cp .env.example .env
  # Generate a real secret key
  SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || openssl rand -hex 32)
  sed -i "s/change-this-to-a-secure-random-string-in-production/$SECRET/" .env
  echo -e "${GREEN}✓ .env created with generated secret key${NC}"
else
  echo -e "${YELLOW}⚠ .env already exists — skipping${NC}"
fi

# ─── 3. Build images ──────────────────────────────────────────────────────────
echo -e "${BLUE}[3/6]${NC} Building Docker images (this takes 3-5 minutes first time)..."
docker compose build --no-cache
echo -e "${GREEN}✓ Images built${NC}"

# ─── 4. Start services ────────────────────────────────────────────────────────
echo -e "${BLUE}[4/6]${NC} Starting services..."
docker compose up -d
echo -e "${GREEN}✓ Services started${NC}"

# ─── 5. Wait for Ollama ───────────────────────────────────────────────────────
echo -e "${BLUE}[5/6]${NC} Waiting for Ollama to be ready..."
MAX_WAIT=120; WAITED=0
until curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; do
  if [ $WAITED -ge $MAX_WAIT ]; then
    echo -e "${RED}✗ Ollama did not start in time. Check: docker logs teamrag_ollama${NC}"; exit 1
  fi
  echo -n "."; sleep 3; WAITED=$((WAITED+3))
done
echo -e "\n${GREEN}✓ Ollama ready${NC}"

# ─── 6. Pull models ───────────────────────────────────────────────────────────
echo -e "${BLUE}[6/6]${NC} Pulling AI models (first time: ~4GB download)..."
echo -e "${YELLOW}  → Pulling mistral:7b (LLM)...${NC}"
docker exec teamrag_ollama ollama pull mistral:7b

echo -e "${YELLOW}  → Pulling nomic-embed-text (embeddings)...${NC}"
docker exec teamrag_ollama ollama pull nomic-embed-text

echo -e "${GREEN}✓ Models ready${NC}"

# ─── Done ─────────────────────────────────────────────────────────────────────
echo -e "\n${GREEN}"
echo "╔═══════════════════════════════════════════════╗"
echo "║          🚀  Setup Complete!                  ║"
echo "╠═══════════════════════════════════════════════╣"
echo "║  Web UI:    http://localhost:3000             ║"
echo "║  API Docs:  http://localhost:8000/docs        ║"
echo "║                                               ║"
echo "║  Login:     admin / admin123                  ║"
echo "║  ⚠ Change password after first login!        ║"
echo "╚═══════════════════════════════════════════════╝"
echo -e "${NC}"
