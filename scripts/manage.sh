#!/usr/bin/env bash
# manage.sh — Common management commands for TeamIntel RAG

GREEN='\033[0;32m'; BLUE='\033[0;34m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

usage() {
  echo -e "${BLUE}TeamIntel RAG — Management Script${NC}"
  echo ""
  echo "Usage: ./scripts/manage.sh [command]"
  echo ""
  echo "Commands:"
  echo "  status      Show status of all services"
  echo "  logs        Tail logs from all services"
  echo "  logs-api    Tail backend API logs only"
  echo "  restart     Restart all services"
  echo "  stop        Stop all services"
  echo "  start       Start all services"
  echo "  reset-db    Reset the database (WARNING: deletes all data)"
  echo "  reset-vec   Reset the vector store (WARNING: deletes all embeddings)"
  echo "  backup      Backup uploads and database"
  echo "  pull-model  Pull a new Ollama model (arg: model name)"
  echo "  models      List available Ollama models"
}

case "$1" in
  status)
    echo -e "${BLUE}Service Status:${NC}"
    docker compose ps
    echo ""
    echo -e "${BLUE}Health Checks:${NC}"
    echo -n "  Backend API:  "; curl -sf http://localhost:8000/health | python3 -m json.tool 2>/dev/null || echo -e "${RED}UNAVAILABLE${NC}"
    echo -n "  Ollama:       "; curl -sf http://localhost:11434/api/tags >/dev/null && echo -e "${GREEN}OK${NC}" || echo -e "${RED}UNAVAILABLE${NC}"
    echo -n "  ChromaDB:     "; curl -sf http://localhost:8001/api/v1/heartbeat >/dev/null && echo -e "${GREEN}OK${NC}" || echo -e "${RED}UNAVAILABLE${NC}"
    echo -n "  Redis:        "; docker exec teamrag_redis redis-cli ping 2>/dev/null | grep -q PONG && echo -e "${GREEN}OK${NC}" || echo -e "${RED}UNAVAILABLE${NC}"
    ;;
  logs)
    docker compose logs -f --tail=100
    ;;
  logs-api)
    docker compose logs -f --tail=100 backend
    ;;
  restart)
    echo -e "${YELLOW}Restarting all services...${NC}"
    docker compose restart
    echo -e "${GREEN}Done${NC}"
    ;;
  stop)
    echo -e "${YELLOW}Stopping all services...${NC}"
    docker compose down
    echo -e "${GREEN}Done${NC}"
    ;;
  start)
    docker compose up -d
    ;;
  reset-db)
    echo -e "${RED}WARNING: This will delete all users, teams, and document records!${NC}"
    read -p "Type 'yes' to confirm: " confirm
    if [ "$confirm" = "yes" ]; then
      docker exec teamrag_backend rm -f /data/team_rag.db
      docker compose restart backend
      echo -e "${GREEN}Database reset. Default admin recreated.${NC}"
    fi
    ;;
  reset-vec)
    echo -e "${RED}WARNING: This will delete all embeddings! Documents must be re-ingested.${NC}"
    read -p "Type 'yes' to confirm: " confirm
    if [ "$confirm" = "yes" ]; then
      docker compose stop chromadb
      docker volume rm teamrag_chroma_data teamrag_chroma_local 2>/dev/null || true
      docker compose start chromadb
      echo -e "${GREEN}Vector store reset.${NC}"
    fi
    ;;
  backup)
    BACKUP_DIR="./backups/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$BACKUP_DIR"
    echo -e "${BLUE}Backing up to $BACKUP_DIR...${NC}"
    docker cp teamrag_backend:/data/team_rag.db "$BACKUP_DIR/team_rag.db" 2>/dev/null && echo "✓ Database" || echo "✗ Database (not found)"
    docker cp teamrag_backend:/data/uploads "$BACKUP_DIR/uploads" 2>/dev/null && echo "✓ Uploads" || echo "✗ Uploads (not found)"
    echo -e "${GREEN}Backup complete: $BACKUP_DIR${NC}"
    ;;
  pull-model)
    if [ -z "$2" ]; then echo "Usage: manage.sh pull-model <model-name>"; exit 1; fi
    echo -e "${BLUE}Pulling model: $2${NC}"
    docker exec teamrag_ollama ollama pull "$2"
    echo -e "${GREEN}Model $2 ready${NC}"
    ;;
  models)
    echo -e "${BLUE}Available Ollama models:${NC}"
    docker exec teamrag_ollama ollama list
    ;;
  *)
    usage
    ;;
esac
