# Crime Intelligence Platform — Backend

AI-powered Crime Intelligence Platform backend (Karnataka State Police Datathon 2026).

## Phase 1 — Project Setup (current)

This phase only sets up project scaffolding, configuration, and DB connections.
No CRUD, auth, or AI logic yet.

### Requirements

- Python 3.12
- PostgreSQL running locally (or accessible via `.env`)
- Neo4j running locally (or accessible via `.env`)

### Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# edit .env with your actual DB credentials
```

### Run

```bash
uvicorn app.main:app --reload
```

Visit:
- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Folder structure

```
backend/
├── app/
│   ├── api/            # Route definitions (Phase 2+) — thin, delegate to services
│   ├── auth/            # JWT / OAuth2 auth logic (Phase 2+)
│   ├── core/             # Settings, logging — cross-cutting config
│   ├── database/         # Postgres + Neo4j connection setup
│   ├── models/           # SQLAlchemy ORM models (Phase 2+)
│   ├── repositories/      # DB access layer (Phase 2+) — no business logic
│   ├── schemas/           # Pydantic request/response models (Phase 2+)
│   ├── services/          # Business logic (Phase 2+) — no DB access, no HTTP
│   ├── utils/             # Shared helpers
│   └── main.py            # FastAPI app entrypoint
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```
