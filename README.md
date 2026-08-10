# AI Incident Management & Knowledge Assistant

Enterprise AI-powered IT incident management and troubleshooting platform.

## Overview

A full-stack application where users describe IT issues and an AI agent progressively troubleshoots through L1 → Diagnostics → L2 → L3 → Human Handoff. Admins manage the human support queue, view analytics, and run model evaluations.

## Architecture

```
User → Streamlit UI → FastAPI Backend → LangGraph Workflow
                                      ↓
                              RAG (ChromaDB + OpenAI Embeddings)
                                      ↓
                         L1 Resolution → User Verification
                                      ↓ (NO)
                              Diagnostics (unique Q&A per round)
                                      ↓
                              Routing Decision
                                      ↓
                         L2 Resolution → User Verification
                                      ↓ (NO)
                         L3 Resolution → User Verification
                                      ↓ (NO)
                              Human Handoff → Admin Queue
```

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, SQLAlchemy, SQLite |
| AI | LangChain, LangGraph 1.x, OpenAI GPT-4o-mini |
| RAG | ChromaDB 1.5.x, langchain-chroma, OpenAI text-embedding-3-small |
| Frontend | Streamlit |
| Auth | JWT (python-jose), bcrypt |
| Evaluation | DeepEval |
| Visualization | Plotly |

## Project Structure

```
AI_Incident_Management/
├── backend/
│   ├── api/           # FastAPI routes (auth, incidents, admin, evaluation)
│   ├── database/      # SQLAlchemy models, connection, repository
│   ├── graph/         # LangGraph workflow (state, nodes, routing, prompts)
│   ├── rag/           # RAG pipeline (loader, embeddings, vectorstore, retriever)
│   ├── services/      # Business logic (auth, incident, memory, analytics, evaluation)
│   └── config.py      # Settings from .env
├── frontend/
│   ├── app.py         # Entry point — login/register, role routing
│   ├── _pages/        # All pages (user + admin), underscore hides from Streamlit
│   ├── components/    # Sidebar, chat, metric cards, incident cards, charts
│   └── utils/         # API client, auth helpers, session management
├── evaluation/
│   ├── dataset.json   # 11 realistic ITSM test cases
│   ├── run_evaluation.py
│   └── metrics.py
├── data/knowledge_base/ITSM_data.csv   # 46,606 real ITSM incident records
├── artifacts/
│   ├── chroma_db/     # Persisted ChromaDB vector store
│   └── incidents.db   # SQLite database
├── tests/             # pytest test suite
├── .env               # Your environment variables (never commit)
├── .env.example       # Template
├── requirements.txt
├── run.py             # Setup/run helper commands
└── smoke_test.py      # End-to-end API acceptance test
```

## Quick Start

### 1. Prerequisites

- Python 3.12
- OpenAI API key

### 2. Environment Setup

```bash
cd AI_Incident_Management
# Copy template
copy .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
pip install langchain-chroma   # if not already installed
```

### 4. Initialize Database

```bash
python run.py init-db
```

### 5. Build ChromaDB Vector Index

**Only needed once** — will not rebuild if the index already exists.

```bash
python run.py init-rag
```

This indexes all 46,606 ITSM records from `data/knowledge_base/ITSM_data.csv`.
Takes approximately 5-10 minutes (OpenAI embedding API calls).

### 6. Start Backend

```bash
uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload
```

Or using run.py:
```bash
python run.py backend
```

### 7. Start Frontend

In a **separate terminal**:

```bash
streamlit run frontend/app.py
```

Or:
```bash
python run.py frontend
```

Open `http://localhost:8501` in your browser.

## Credentials

| Account | Username | Password | Role |
|---------|----------|----------|------|
| Admin (Human Agent) | `admin` | `Admin@1234` | admin |
| User 1 | `Arif` | `User@1234` | user |
| User 2 | `vrushali16` | `User@1234` | user |

To create additional users: register via the Streamlit login screen.

To create a new admin via CLI:
```bash
python run.py setup-admin
```

## Environment Variables

See `.env.example` for all variables. Key ones:

```env
OPENAI_API_KEY=sk-...          # Required for LLM + embeddings
LLM_MODEL=gpt-4o-mini          # LLM model name
SECRET_KEY=...                  # JWT signing key (auto-generated)
DATABASE_URL=sqlite:///./artifacts/incidents.db
CHROMA_PATH=./artifacts/chroma_db
```

## API Endpoints

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | `/auth/register` | Register new user | Public |
| POST | `/auth/login` | Login, get JWT | Public |
| GET | `/auth/me` | Current user profile | Any |
| POST | `/incidents` | Create new incident | User |
| POST | `/incidents/{thread_id}/resume` | Resume with user answer | User |
| GET | `/incidents/history` | User's incident list | User |
| GET | `/incidents/{incident_id}` | Incident detail | User (own) |
| GET | `/admin/dashboard` | Stats overview | Admin |
| GET | `/admin/incidents` | All incidents | Admin |
| GET | `/admin/handoffs` | Human handoff queue | Admin |
| POST | `/admin/incidents/{id}/take-ownership` | Assign to admin | Admin |
| POST | `/admin/incidents/{id}/resolve` | Mark resolved | Admin |
| GET | `/admin/analytics` | Full analytics | Admin |
| GET | `/admin/evaluations` | DeepEval results | Admin |
| POST | `/admin/evaluations/run` | Run evaluation | Admin |
| GET | `/admin/users` | User management | Admin |
| PATCH | `/admin/users/{id}` | Update user | Admin |
| GET | `/system/health` | System status | Any |

## Workflow Details

### Incident Flow

1. **User** submits issue → RAG retrieves relevant ITSM knowledge
2. **L1 Resolution** — basic steps shown → user answers YES/NO
3. If NO → **Diagnostics** — AI asks targeted questions (never repeats)
4. After 1-3 diagnostic rounds → **Routing Decision** → L2
5. **L2 Resolution** — specialist steps using diagnostic answers → YES/NO
6. If NO → **L3 Resolution** — expert analysis → YES/NO
7. If NO → **Human Handoff** → appears in admin queue

### Memory Architecture

- Each incident has a unique `thread_id` and `incident_id`
- `MemorySaver` provides in-session checkpointing
- SQLite DB provides cross-restart persistence
- `resume_incident()` restores from DB when MemorySaver is empty (after restart)

## DeepEval Evaluation

Run from Admin → Model Evaluation → [Run Evaluation]:

Evaluates 5 metrics:
- **Faithfulness** — AI responses grounded in retrieved context
- **Answer Relevancy** — response relevance to the question
- **Contextual Relevancy** — retrieved docs relevant to query
- **Contextual Precision** — precision of retrieved context
- **Contextual Recall** — recall of relevant context

Results are persisted in the `evaluations` table and shown with trend charts.

## Running Tests

```bash
cd AI_Incident_Management
pytest tests/ -v
```

## End-to-End Acceptance Test

```bash
# Ensure backend is running first
python smoke_test.py
```

This validates: login, incident creation, L1, diagnostics (3 unique questions),
L2, L3, human handoff, admin handoffs API, and data isolation.

## Troubleshooting

**Backend won't start:**
- Check `artifacts/` directory exists: `mkdir artifacts`
- Check `.env` has valid settings
- Run `python run.py init-db` first

**ChromaDB errors:**
- Delete `artifacts/chroma_db/` and re-run `python run.py init-rag`
- Ensure `langchain-chroma` is installed: `pip install langchain-chroma`

**Login fails:**
- Confirm backend is running on port 8000
- Default admin: `admin` / `Admin@1234`

**LLM errors:**
- Confirm `OPENAI_API_KEY` is set in `.env`
- The system has fallback responses if LLM is unavailable

**passlib/bcrypt errors:**
- This project uses `bcrypt` directly (not passlib)
- Install: `pip install bcrypt>=4.0`

## Security Notes

- Passwords hashed with bcrypt (12 rounds)
- JWT tokens expire after 8 hours
- API key never logged or exposed
- User data isolation enforced at API level
- Admin routes require `role=admin` JWT claim
- No secrets hardcoded in source code
