# AI Incident Management & Knowledge Assistant

An enterprise-grade AI-powered IT Incident Management and Troubleshooting platform built with FastAPI, LangGraph, RAG, ChromaDB, and Streamlit.

---

## Architecture

```
User / Admin
    │
    ▼
Streamlit Frontend (Port 8501)
    │  REST API calls
    ▼
FastAPI Backend (Port 8000)
    ├── Authentication (JWT)
    ├── Incident Management API
    ├── Admin API
    └── Evaluation API
         │
         ├── LangGraph Workflow
         │   ├── RAG Node → ChromaDB
         │   ├── L1 Resolution
         │   ├── Diagnostics
         │   ├── Routing Decision
         │   ├── L2 Resolution
         │   ├── L3 Resolution
         │   └── Human Handoff
         │
         ├── SQLAlchemy → SQLite Database
         └── DeepEval Evaluation Pipeline
```

### Incident Workflow

```
START → RAG → L1 Resolution → User Verification
                                    │
                              YES ──┤──▶ FINAL RESPONSE → END
                                    │
                              NO ───┴──▶ Diagnostics → Routing Decision
                                                │
                                        ┌───────┴────────┐
                                        ▼                ▼
                                  L2 Resolution    MORE_DIAGNOSTICS
                                        │
                                  User Verification
                                        │
                              YES ──────┤──▶ FINAL RESPONSE
                                        │
                              NO ───────┴──▶ L3 Resolution
                                                 │
                                           User Verification
                                                 │
                                       YES ──────┤──▶ FINAL RESPONSE
                                                 │
                                       NO ───────┴──▶ HUMAN HANDOFF
```

---

## Features

### User Features
- 🔐 Secure login & self-registration
- 🤖 AI-powered troubleshooting (L1 → L2 → L3)
- 💬 ChatGPT-style conversation interface
- 📋 Persistent incident history (survives restarts)
- 🔍 Full incident details with conversation timeline

### Admin Features
- 🎛️ Admin dashboard with key metrics
- 🚨 Human handoff queue management
- 📋 All incidents across all users
- 📊 Analytics with Plotly charts
- 🧪 DeepEval model evaluation (5 metrics)
- 👥 User management
- ⚙️ System health monitoring

### AI / RAG
- ChromaDB vector store (persistent, not rebuilt on restart)
- Similarity search over 7 knowledge base guides
- LangGraph stateful workflow with memory
- Incident-specific conversation memory (data isolation enforced)
- L1/L2/L3 resolution with structured JSON outputs

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, Uvicorn |
| Database | SQLAlchemy 2, SQLite |
| AI/LLM | LangChain, LangGraph, OpenAI GPT-4o-mini |
| Vector DB | ChromaDB |
| Embeddings | OpenAI text-embedding-3-small (or HuggingFace local) |
| Frontend | Streamlit |
| Evaluation | DeepEval (5 metrics) |
| Auth | JWT (python-jose), bcrypt |
| Charts | Plotly |

---

## Project Structure

```
AI_Incident_Management/
├── backend/
│   ├── api/           # FastAPI routes (auth, incidents, admin, evaluation)
│   ├── database/      # SQLAlchemy models, connection, repository
│   ├── graph/         # LangGraph state, nodes, routing, workflow, prompts
│   ├── rag/           # ChromaDB, embeddings, document loader, retriever
│   ├── services/      # Business logic (auth, incident, memory, analytics, evaluation)
│   └── config.py      # Pydantic settings (env vars)
├── frontend/
│   ├── app.py         # Streamlit entry point
│   ├── pages/         # All pages (user + admin)
│   ├── components/    # Reusable UI components
│   └── utils/         # API client, auth helpers, session helpers
├── evaluation/
│   ├── dataset.json   # 11 realistic test cases
│   ├── run_evaluation.py
│   └── metrics.py
├── data/knowledge_base/  # Drop .txt/.pdf/.md/.docx files here
├── artifacts/
│   ├── chroma_db/     # Persistent vector database
│   └── incidents.db   # SQLite database
├── tests/             # Pytest test suite
├── .env.example       # Environment variable template
├── requirements.txt
├── run.py             # Convenience runner script
└── README.md
```

---

## Installation

### 1. Prerequisites
- Python 3.12
- An OpenAI API key (or configure Ollama for local inference)

### 2. Clone / Navigate to project
```bash
cd AI_Incident_Management
```

### 3. Create virtual environment
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

---

## Configuration

### 5. Create .env file
```bash
cp .env.example .env
```

Edit `.env` and set the required values:

```env
OPENAI_API_KEY=sk-your-openai-api-key-here
LLM_MODEL=gpt-4o-mini
SECRET_KEY=your-random-secret-key-here
```

Generate a secure SECRET_KEY:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Database Setup

### 6. Initialize database
```bash
python run.py init-db
```

---

## Admin Account Setup

### 7. Create admin account
```bash
python run.py setup-admin
```

Enter your desired admin username, email, and password interactively.

> **Note:** If you skip this step, the backend will auto-create an admin on first start and print the password to the console logs. **Save it immediately.**

---

## Knowledge Base Setup

### 8. Add documents (optional)
The system ships with 7 built-in troubleshooting guides covering:
- VPN issues
- Network connectivity
- Email / Outlook
- Authentication & MFA
- Server infrastructure
- Router/switch
- Camera/webcam

To add your own documents, place `.txt`, `.pdf`, `.md`, or `.docx` files in:
```
data/knowledge_base/
```

---

## ChromaDB Setup

### 9. Build vector store
```bash
python run.py init-rag
```

This only needs to run once. The vector store persists to `artifacts/chroma_db/` and is reloaded on subsequent starts without rebuilding.

---

## Running the Application

### Start Backend
```bash
# Option 1: Using run.py
python run.py backend

# Option 2: Direct uvicorn
uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000
```

### Start Frontend (new terminal)
```bash
# Option 1: Using run.py
python run.py frontend

# Option 2: Direct streamlit
streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Access the application at: **http://localhost:8501**

---

## Creating Users

### Admin account
Created via `python run.py setup-admin` (see above).

### Regular users
Users can self-register on the login page using the **Register** tab.

---

## Running DeepEval

### Run from admin UI
1. Login as admin
2. Navigate to **Model Evaluation**
3. Click **▶️ Run Evaluation**

### Run from CLI
```bash
python evaluation/run_evaluation.py
```

### Run standalone tests only
```bash
python run.py test
```

---

## Usage Guide

### As a User:
1. Login at http://localhost:8501
2. Click **➕ New Incident**
3. Describe your technical issue
4. Follow the AI troubleshooting steps
5. Answer YES/NO when asked if the issue was resolved
6. If NO, answer the diagnostic questions
7. The AI will escalate through L2 → L3 → Human Handoff if needed
8. View previous incidents in **My Incidents**

### As an Admin:
1. Login with admin credentials
2. Monitor the **Admin Dashboard** for overall metrics
3. Check **Human Handoffs** for escalated incidents
4. View all incidents in **All Incidents**
5. Review AI performance in **Model Evaluation**
6. Manage users in **Users**
7. Check system health in **System**

---

## Testing

```bash
# Run all tests
python run.py test

# Run specific test file
pytest tests/test_auth.py -v
pytest tests/test_workflow.py -v
pytest tests/test_memory.py -v
pytest tests/test_incidents.py -v
pytest tests/test_evaluation.py -v
```

---

## Acceptance Test Checklist

The following scenario verifies end-to-end functionality:

| Step | Action | Expected Result |
|------|--------|----------------|
| 1 | Register user@test.com | Account created |
| 2 | Create "VPN is not connecting" incident | New incident started |
| 3 | AI performs RAG | Documents retrieved from knowledge base |
| 4 | L1 displays resolution steps | Steps shown before verification |
| 5 | User answers NO | Diagnostic phase begins |
| 6-7 | AI asks diagnostic questions | No question repeated |
| 8-9 | AI routes to L2, displays steps | L2 resolution shown before verification |
| 10 | User answers NO | L3 phase begins |
| 11 | L3 displays steps | Advanced steps shown before verification |
| 12 | User answers NO | Human handoff created |
| 13 | Incident saved as ESCALATED | Status = ESCALATED |
| 14 | Incident in My Incidents | Visible immediately |
| 15 | Admin login | Admin dashboard shows Escalated: 1 |
| 16 | Admin opens Human Handoffs | VPN incident visible |
| 17 | Admin opens incident | Full lifecycle visible |
| 18 | Create second incident | First incident memory isolated |
| 19 | Restart backend/frontend | Previous incidents still visible |
| 20 | Click old incident | Historical conversation loads (no re-run) |
| 21 | Admin runs DeepEval | 5 metrics calculated and displayed |

---

## Troubleshooting

### Backend won't start
- Check Python version: `python --version` (requires 3.12+)
- Check all dependencies installed: `pip install -r requirements.txt`
- Check `.env` file exists with required values

### ChromaDB errors
```bash
# Rebuild vector store
python run.py init-rag
```

### "No LLM configured"
- Set `OPENAI_API_KEY` in `.env`
- Or install Ollama and run `ollama pull llama3.2`

### Database errors
```bash
# Re-initialize (non-destructive)
python run.py init-db
```

### Port already in use
```bash
# Kill process on port 8000 (Windows)
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

---

## Security Notes

- Passwords are hashed with bcrypt (never stored plaintext)
- JWT tokens expire after 8 hours (configurable)
- API keys loaded from environment variables only (never in source code)
- Users can only access their own incidents (enforced at API level)
- API keys never displayed in System Health page
- CORS restricted to localhost:8501
