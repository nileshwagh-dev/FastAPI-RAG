# TeamIntel RAG Platform

> Self-hosted AI-powered weekly report intelligence for teams.  
> Upload reports → Ask questions → Get structured answers. 100% local, no cloud.

## Quick Start

```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

Then open **http://localhost:3000** — Login: `admin / admin123`

## What It Does

- 📂 **Ingest** PDF, Word, Excel, Markdown reports from all your teams
- 🔍 **Query** with 6 intelligent modes: weekly summary, cross-team comparison, blocker tracking, goals vs progress, monthly rollup, freeform
- 🔒 **Secure** — team-scoped data, RBAC, JWT auth
- 🏠 **Local** — Ollama (mistral:7b) runs entirely on your server

## Stack

`FastAPI` + `ChromaDB` + `Ollama (mistral:7b)` + `React` + `Docker`

## Documentation

See [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) for full technical docs.

## Management

```bash
./scripts/manage.sh status    # Check all services
./scripts/manage.sh logs      # View logs
./scripts/manage.sh backup    # Backup data
./scripts/manage.sh --help    # All commands
```
