# TeamIntel RAG Platform — Technical Documentation

## Table of Contents
1. [System Overview](#1-system-overview)
2. [Architecture](#2-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Project Structure](#4-project-structure)
5. [Deployment Guide](#5-deployment-guide)
6. [User Guide](#6-user-guide)
7. [API Reference](#7-api-reference)
8. [RAG Pipeline Deep Dive](#8-rag-pipeline-deep-dive)
9. [Security & Access Control](#9-security--access-control)
10. [Performance Tuning](#10-performance-tuning)
11. [Troubleshooting](#11-troubleshooting)
12. [Roadmap & Extensions](#12-roadmap--extensions)

---

## 1. System Overview

**TeamIntel RAG** is a fully self-hosted, AI-powered platform that allows engineering and business teams to upload weekly reports in any format (PDF, DOCX, XLSX, TXT, Markdown) and ask sophisticated natural language questions against them.

### Core Capabilities

| Capability | Description |
|---|---|
| 📂 Multi-format ingestion | Parses PDF, Word, Excel, and text files automatically |
| 🧠 Local LLM (Ollama) | 100% on-premise — no data leaves your server |
| 🔍 Semantic search | Vector embeddings for meaning-based retrieval (not just keyword) |
| 🏢 Multi-tenant isolation | Each team's data is stored in separate vector namespaces |
| 🔒 Role-based access | Admin, Team Lead, Member roles with enforced data scoping |
| 📊 6 query modes | Weekly summary, cross-team, blockers, goals, monthly rollup, freeform |
| 🚀 Docker deployment | Single command setup, zero external dependencies |

### Who Uses What

```
Admin
  ├── Sees ALL teams' documents
  ├── Cross-team comparison queries
  ├── Monthly rollup across entire org
  ├── Manages users and teams
  └── Admin dashboard with org stats

Team Lead / Member
  ├── Uploads reports for their team
  ├── Queries only their team's data
  ├── Weekly summaries, blockers, goals
  └── Freeform questions (scoped to team)
```

---

## 2. Architecture

### High-Level Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                        User's Browser                          │
│                    React SPA (port 3000)                       │
└──────────────────────────┬─────────────────────────────────────┘
                           │ HTTP / REST API
┌──────────────────────────▼─────────────────────────────────────┐
│               Nginx Reverse Proxy (port 80)                    │
│         Routes /api/* → backend, /* → React SPA               │
└──────────────────────────┬─────────────────────────────────────┘
                           │
┌──────────────────────────▼─────────────────────────────────────┐
│                FastAPI Backend (port 8000)                     │
│                                                                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │  Auth    │  │Documents │  │  Query   │  │   Admin      │  │
│  │  Router  │  │  Router  │  │  Router  │  │   Router     │  │
│  └──────────┘  └────┬─────┘  └────┬─────┘  └──────────────┘  │
│                     │             │                            │
│              ┌──────▼──────┐ ┌────▼──────┐                   │
│              │  Ingestion  │ │    RAG    │                   │
│              │  Pipeline   │ │  Engine  │                   │
│              └──────┬──────┘ └────┬──────┘                   │
└─────────────────────┼─────────────┼──────────────────────────┘
                      │             │
       ┌──────────────┼─────────────┼──────────────────┐
       │              │             │                  │
┌──────▼──────┐ ┌─────▼──────┐ ┌───▼──────┐ ┌────────▼────┐
│   SQLite    │ │  ChromaDB  │ │  Ollama  │ │   Redis     │
│  (metadata) │ │  (vectors) │ │  (LLM)   │ │  (queue)    │
└─────────────┘ └────────────┘ └──────────┘ └─────────────┘
```

### Ingestion Pipeline

```
File Upload
    │
    ▼
┌─────────────┐
│   Parser    │  PDF→pdfplumber, DOCX→python-docx,
│             │  XLSX→openpyxl, TXT/MD→native
└──────┬──────┘
       │  raw text
       ▼
┌─────────────┐
│   Chunker   │  Paragraph-aware splitting
│             │  800 chars / 150 char overlap
└──────┬──────┘
       │  List[chunk]
       ▼
┌─────────────┐
│  Embedder   │  Ollama nomic-embed-text
│             │  768-dim vectors per chunk
└──────┬──────┘
       │  List[vector]
       ▼
┌─────────────────────────┐
│    ChromaDB Storage     │
│  team_{id} collection   │  ← team-scoped
│  all_teams collection   │  ← admin cross-team
└─────────────────────────┘
```

### Query Pipeline

```
User Question
    │
    ▼
┌─────────────┐
│  Embedder   │  Same nomic-embed-text model
│             │  Question → 768-dim vector
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Vector ANN  │  ChromaDB cosine similarity search
│   Search    │  Returns top-K most relevant chunks
└──────┬──────┘
       │  context chunks + metadata
       ▼
┌──────────────┐
│   Prompt     │  Mode-specific template
│  Builder     │  (weekly/cross/blockers/goals/monthly/free)
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Ollama     │  mistral:7b at temperature 0.1
│  Inference   │  max 4096 context window
└──────┬───────┘
       │  answer + sources
       ▼
   Response
```

---

## 3. Technology Stack

### Backend
| Component | Technology | Why |
|---|---|---|
| API Framework | FastAPI | Async, auto-docs, fast |
| Database (metadata) | SQLite + SQLAlchemy async | Zero-config, sufficient for 20+ teams |
| Vector Database | ChromaDB | Local, Docker-native, cosine similarity |
| LLM Runtime | Ollama + mistral:7b | Best 8GB RAM/no-GPU performance |
| Embeddings | nomic-embed-text | High quality 768-dim, free, local |
| Auth | JWT (python-jose) + bcrypt | Industry standard, stateless |
| PDF parsing | pdfplumber | Table-aware, accurate |
| DOCX parsing | python-docx | Full table + paragraph support |
| XLSX parsing | openpyxl | Multi-sheet aware |
| Background jobs | FastAPI BackgroundTasks | Simple, no worker process needed |

### Frontend
| Component | Technology | Why |
|---|---|---|
| Framework | React 18 | Industry standard SPA |
| Routing | React Router v6 | Nested routes, loader |
| Styling | Tailwind CSS | Utility-first, consistent |
| HTTP Client | Axios | Interceptors for JWT |
| Markdown | react-markdown | Render AI answers beautifully |
| File Upload | react-dropzone | Drag-and-drop UX |
| Charts | Recharts | Admin dashboard charts |
| Icons | lucide-react | Clean, consistent |

### Infrastructure
| Service | Purpose |
|---|---|
| Docker Compose | Orchestration |
| Nginx | Reverse proxy + SPA serving |
| Redis | Available for job queue extension |
| Named volumes | Persistent data across restarts |

---

## 4. Project Structure

```
team-rag/
├── docker-compose.yml          ← Full stack orchestration
├── .env.example                ← Environment template
├── .env                        ← Your actual env (gitignored)
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py             ← FastAPI app entry point
│       ├── core/
│       │   ├── config.py       ← All settings (env-driven)
│       │   ├── database.py     ← SQLAlchemy models + init
│       │   ├── security.py     ← JWT + password hashing
│       │   └── vector_store.py ← ChromaDB client
│       ├── api/
│       │   ├── auth.py         ← /api/auth/* routes
│       │   ├── documents.py    ← /api/documents/* routes
│       │   ├── query.py        ← /api/query/* routes
│       │   ├── teams.py        ← /api/teams/* routes
│       │   ├── admin.py        ← /api/admin/* routes
│       │   └── deps.py         ← Auth dependency injection
│       └── services/
│           ├── parser.py       ← Document parsing (all formats)
│           ├── embeddings.py   ← Ollama embedding calls
│           ├── ingestion.py    ← Full ingest pipeline
│           ├── prompts.py      ← All 6 prompt templates
│           └── rag.py          ← Retrieval + LLM generation
│
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── src/
│       ├── App.jsx             ← Router setup
│       ├── main.jsx
│       ├── index.css           ← Design system + CSS vars
│       ├── api/client.js       ← All API calls
│       ├── hooks/useAuth.jsx   ← Auth context
│       ├── components/
│       │   └── Layout.jsx      ← Sidebar navigation
│       └── pages/
│           ├── LoginPage.jsx
│           ├── DashboardPage.jsx
│           ├── QueryPage.jsx   ← Main intelligence UI
│           ├── UploadPage.jsx
│           ├── DocumentsPage.jsx
│           ├── TeamsPage.jsx
│           └── AdminPage.jsx
│
├── scripts/
│   ├── setup.sh               ← First-time setup (run once)
│   └── manage.sh              ← Day-to-day management
│
└── docs/
    └── DOCUMENTATION.md       ← This file
```

---

## 5. Deployment Guide

### Prerequisites
- Ubuntu 22.04 LTS (or any Linux with Docker)
- Docker Engine 24+ and Docker Compose Plugin
- Minimum 8GB RAM, 4 CPU cores, 20GB free disk
- Internet access for first-time model download (~4GB)

### First-Time Setup (Single Command)

```bash
# 1. Clone or copy the project
cd /opt
git clone <your-repo> team-rag   # or scp the folder

# 2. Run setup
cd team-rag
chmod +x scripts/setup.sh
./scripts/setup.sh
```

The setup script will:
1. Validate Docker is installed
2. Generate a secure `.env` with a random SECRET_KEY
3. Build all Docker images
4. Start all services
5. Wait for Ollama to be ready
6. Download `mistral:7b` (~4.1GB) and `nomic-embed-text` (~274MB)

### Manual Setup (Step by Step)

```bash
# Copy and edit .env
cp .env.example .env
# Edit SECRET_KEY to something secure
nano .env

# Build and start
docker compose build
docker compose up -d

# Pull Ollama models (after Ollama is healthy)
docker exec teamrag_ollama ollama pull mistral:7b
docker exec teamrag_ollama ollama pull nomic-embed-text
```

### Access Points

| Service | URL | Credentials |
|---|---|---|
| Web UI | http://your-server:3000 | admin / admin123 |
| API Docs | http://your-server:8000/docs | — |
| Ollama API | http://your-server:11434 | — |
| ChromaDB | http://your-server:8001 | — |

### ⚠️ First-Login Security Checklist
1. Log in as admin
2. Go to Admin → Users → Change admin password immediately
3. Create team-specific users and assign them to teams
4. Rotate SECRET_KEY in `.env` and restart backend

---

## 6. User Guide

### For Admins

**Setting up teams:**
1. Login as admin
2. Go to **Teams** → **New Team**
3. Enter team name and description
4. Go to **Admin** → **Add User**
5. Create a user, assign role `team_lead`, select their team

**Querying across all teams:**
1. Go to **Query Intelligence**
2. Select **Cross-Team** or **Monthly Rollup**
3. Leave team filter empty to include all teams
4. Click **Run Query**

### For Team Leads

**Uploading a weekly report:**
1. Go to **Upload Reports**
2. Set the **Week** (auto-filled to current week, e.g. `2024-W42`)
3. Drag & drop your PDF/DOCX/XLSX/MD file
4. Click **Upload** — processing happens in the background
5. Check **Documents** page to confirm status = `ready` (takes 1–2 min)

**Querying your team's reports:**
1. Go to **Query Intelligence**
2. Select a query mode (Weekly Summary is a good start)
3. Set the week label to match what you uploaded
4. Click **Run Query**
5. Results include source attribution — expand "X sources used" to see which files were referenced

### Week Label Format

Use ISO week format: `YYYY-Www`
- Week 1 of 2024: `2024-W01`
- Week 42 of 2024: `2024-W42`
- Current week auto-fills on upload

---

## 7. API Reference

All endpoints are documented interactively at `http://localhost:8000/docs`

### Authentication

```http
POST /api/auth/login
Content-Type: application/x-www-form-urlencoded
username=admin&password=admin123

Response: { "access_token": "eyJ...", "token_type": "bearer", "user": {...} }
```

All other endpoints require: `Authorization: Bearer <token>`

### Key Endpoints

```
POST /api/documents/upload          Upload a file for ingestion
GET  /api/documents/                List documents (scoped by role)
GET  /api/documents/{id}/status     Check ingestion status

POST /api/query/weekly-summary      Get weekly team summary
POST /api/query/cross-team          Cross-team comparison (admin)
POST /api/query/blockers            Surface blockers/risks
POST /api/query/goals-progress      Goals vs actuals
POST /api/query/monthly-rollup      Monthly org report (admin)
POST /api/query/ask                 Freeform question

GET  /api/teams/                    List all teams
POST /api/teams/                    Create team (admin)

GET  /api/admin/stats               Org-level statistics
GET  /api/admin/users               All users (admin)
POST /api/auth/register             Create user (admin)
```

---

## 8. RAG Pipeline Deep Dive

### Why These Chunking Parameters?

| Parameter | Value | Reasoning |
|---|---|---|
| `CHUNK_SIZE` | 800 chars | Fits ~200 tokens — enough context, small enough to be specific |
| `CHUNK_OVERLAP` | 150 chars | ~19% overlap prevents losing context at chunk boundaries |
| `TOP_K_RESULTS` | 8 | Balances context richness vs LLM context window (4096 tokens) |

### Why mistral:7b for 8GB RAM?

On a server with 8GB RAM and no GPU:
- `mistral:7b` uses ~4.5GB RAM running via Ollama's CPU inference
- Leaves ~3.5GB for OS + other services
- Generates ~5-15 tokens/sec on CPU (acceptable for batch report queries)
- Excellent instruction-following for structured outputs

**Alternative models:**
```bash
# Faster, less RAM (2GB), slightly lower quality
docker exec teamrag_ollama ollama pull llama3.2:3b

# Then update .env:
OLLAMA_MODEL=llama3.2:3b
docker compose restart backend
```

### Why nomic-embed-text for Embeddings?

- 768-dimensional embeddings (high quality)
- Only ~274MB model size
- Runs separately from the LLM (doesn't compete for RAM)
- Significantly better quality than all-minilm for document retrieval

### Prompt Engineering Principles

All prompts use:
1. **Low temperature (0.1)** — Prioritizes factual accuracy over creativity
2. **Structured output** — Numbered sections force organized responses
3. **Source grounding** — "Base answers strictly on provided context" reduces hallucination
4. **Role context** — System prompt specifies the AI is a "team report analyst"

---

## 9. Security & Access Control

### Role Matrix

| Action | Admin | Team Lead | Member |
|---|---|---|---|
| Upload for own team | ✓ | ✓ | ✗ |
| Upload for any team | ✓ | ✗ | ✗ |
| Query own team data | ✓ | ✓ | ✓ |
| Query all teams data | ✓ | ✗ | ✗ |
| Create teams | ✓ | ✗ | ✗ |
| Create users | ✓ | ✗ | ✗ |
| View admin stats | ✓ | ✗ | ✗ |

### Data Isolation

- Each team has its own ChromaDB collection (`team_{uuid}`)
- All vector queries for non-admin users include a `team_id` filter
- Admin cross-team queries use a separate `all_teams` collection
- File uploads stored in `/data/uploads/{team_id}/` (filesystem isolation)

### JWT Configuration

- Tokens expire after 8 hours (configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`)
- Tokens contain: `user_id`, `role`, `team_id`
- Server-side validation on every protected request

### Production Hardening Checklist

```bash
# 1. Change admin password immediately after setup
# 2. Rotate SECRET_KEY in .env
# 3. Restrict ports — only expose 3000 externally
# Add to docker-compose.yml: remove host port bindings for internal services
#   e.g. chromadb, redis, ollama should NOT be exposed to internet

# 4. Enable HTTPS with Let's Encrypt + Nginx (add to nginx.conf)
# 5. Set up regular backups: ./scripts/manage.sh backup
# 6. Consider fail2ban for brute-force protection on port 3000
```

---

## 10. Performance Tuning

### For 8GB RAM / No GPU (Current Setup)

```ini
# .env tuning for best performance
OLLAMA_MODEL=mistral:7b        # or llama3.2:3b for faster responses
CHUNK_SIZE=600                  # Smaller = faster embedding, less context
TOP_K_RESULTS=6                 # Fewer = faster retrieval + smaller prompt
```

Expected performance on 8GB RAM, 4-core CPU:
- Document ingestion: ~30-60 sec per 10-page PDF
- Query response time: 30-90 seconds (LLM generation is the bottleneck)
- Concurrent users: 2-3 (LLM runs synchronously)

### For 16GB RAM (No GPU)

```ini
OLLAMA_MODEL=llama3.1:8b       # Higher quality
CHUNK_SIZE=800
TOP_K_RESULTS=10
```
Expected response time: 20-50 seconds

### For 16GB RAM + GPU (NVIDIA)

Add to `docker-compose.yml` under the `ollama` service:
```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: 1
          capabilities: [gpu]
```
Expected response time: 3-10 seconds

---

## 11. Troubleshooting

### Ollama won't start / models not loading

```bash
# Check logs
docker logs teamrag_ollama

# Verify memory — Ollama needs 4.5GB free for mistral:7b
free -h

# If memory is tight, switch to smaller model
docker exec teamrag_ollama ollama pull llama3.2:3b
# Update OLLAMA_MODEL=llama3.2:3b in .env
docker compose restart backend
```

### Document stuck in "processing"

```bash
# Check backend logs for ingestion errors
docker logs teamrag_backend | grep -i "error\|ingestion"

# Common causes:
# 1. Corrupted/password-protected PDF
# 2. Empty document
# 3. Ollama not responding to embedding requests
```

### Query returns "No reports found"

- Verify document status is `ready` (not `processing` or `failed`)
- Check week_label matches exactly: `2024-W42` not `2024-w42` or `week 42`
- For admin cross-team queries: check at least one team has `ready` documents
- Vector store may need a moment after ingestion: wait 30 seconds and retry

### ChromaDB connection errors

```bash
docker logs teamrag_chroma
# If ChromaDB is unhealthy, the backend falls back to local persistent mode
# Check: docker exec teamrag_backend cat /data/chroma/  (should exist)
```

### Frontend shows blank page / 502 errors

```bash
# Check if backend is healthy
curl http://localhost:8000/health

# Check nginx logs
docker logs teamrag_frontend

# Restart stack
docker compose restart
```

---

## 12. Roadmap & Extensions

### Immediate Enhancements (Low Effort)

- **Email notifications** — Notify team leads when their upload is processed
- **Scheduled digests** — Auto-generate Monday morning summaries via cron
- **Export to PDF** — Download query results as formatted PDFs
- **Document versioning** — Track report versions for the same week

### Medium-Term (Moderate Effort)

- **Streaming responses** — Show AI answer word-by-word for better UX
- **Feedback loop** — Thumbs up/down on answers to improve prompts
- **Slack/Teams integration** — Query via slash command from chat
- **Multi-language** — Support reports in Hindi, German, etc.

### Long-Term (Significant Effort)

- **PostgreSQL migration** — Replace SQLite for high-concurrency production
- **Celery workers** — Proper async job queue for parallel ingestion
- **Fine-tuned embeddings** — Domain-specific embedding model training
- **Graph RAG** — Link team entities across reports for relationship queries
- **Upgrade to larger model** — When you add GPU, switch to mixtral:8x7b

### Switching LLM Models

```bash
# List available models
./scripts/manage.sh models

# Pull a new model
./scripts/manage.sh pull-model llama3.1:8b

# Activate it
echo "OLLAMA_MODEL=llama3.1:8b" >> .env
docker compose restart backend
```
