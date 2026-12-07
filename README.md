# AI Incident Management

Enterprise AI-powered IT incident management platform — built with **FastAPI**, **LangGraph**, **MCP**, **A2A**, **CrewAI**, **Anthropic Claude**, and a **Next.js** frontend.

---

## Architecture Overview

```
Next.js UI (port 3000)  — server-side proxy, httpOnly session cookie
    │
    ▼
FastAPI (port 8000)  ← /auth  /incidents  /admin  /mcp  /agents
    │
    ▼
IncidentService
    │
    ▼
LangGraph Workflow (stateful orchestrator — checkpointed via MemorySaver)
    │
    ├── RAG Node ──────────────────────► MCPClient
    │                                      └─► POST /mcp/tools/call
    │                                            └─► search_knowledge_base → ChromaDB
    │
    ├── L1 Node ──► CrewAI L1 Crew  ◄── A2A AgentCard  GET /agents/l1_agent
    ├── L2 Node ──► CrewAI L2 Crew  ◄── A2A AgentCard  GET /agents/l2_agent
    ├── L3 Node ──► CrewAI L3 Crew  ◄── A2A AgentCard  GET /agents/l3_agent
    │
    ├── Diagnostics Node ─────────────► MCPClient (RAG refresh on round 1)
    │
    ├── Routing Decision ─────────────► LLM → L2 | MORE_DIAGNOSTICS | HUMAN_HANDOFF
    │
    ├── Human Handoff ────────────────► SQLite HumanHandoff record
    │
    └── Persist Incident ─────────────► SQLite Incident record (full state snapshot)

MCP Server (also available standalone on port 8001)
    ├── search_knowledge_base  → RAG retriever → ChromaDB
    ├── create_incident        → SQLite
    ├── get_incident_status    → SQLite
    ├── escalate_incident      → SQLite
    └── list_handoffs          → SQLite

A2A Agent endpoints
    ├── GET  /agents               → list all AgentCards
    ├── GET  /agents/{id}          → single AgentCard
    └── POST /agents/{id}/tasks    → delegate task → CrewAI crew → LLM
```

---

## Frameworks

| Framework | Role | Where |
|-----------|------|--------|
| **FastAPI** | REST API gateway, JWT auth, CORS, router mounting | `backend/api/` |
| **LangGraph** | Stateful workflow orchestration, checkpointing, human-in-the-loop | `backend/graph/` |
| **MCP** | Model Context Protocol — canonical tool execution layer | `backend/mcp_server/` |
| **A2A** | Agent-to-Agent protocol — AgentCard discovery + task delegation | `backend/a2a/` |
| **CrewAI** | Multi-agent reasoning for L1 / L2 / L3 resolution tiers | `backend/crews/` |
| **Tools & Agents** | MCP tools: `search_knowledge_base`, `create_incident`, `get_incident_status`, `escalate_incident`, `list_handoffs` | `backend/mcp_server/tools.py` |

### Framework Design Decisions

- **MCP is the single source of truth for tools.** LangGraph nodes never call RAG or the database directly — all tool calls route through `MCPClient → POST /mcp/tools/call → MCP handler`.
- **LangGraph is the workflow orchestrator, not a tool executor.** The old `@tool` / `ToolNode` / `llm.bind_tools()` architecture has been replaced. Nodes call MCP directly.
- **CrewAI handles reasoning only.** It does not call tools or databases itself. The RAG context it receives was fetched by the `rag_node` via MCP before the crew runs.
- **A2A is separate from MCP.** A2A handles agent-to-agent task delegation (L1→L2→L3). MCP handles tool invocations. They are complementary, not alternatives.

---

## Project Structure

```
backend/
├── api/           FastAPI app (main.py, routers: auth, incidents, admin, evaluation)
├── mcp_server/    MCP server — tools.py, router.py, app.py, client.py
├── a2a/           A2A protocol — schemas.py, agent_cards.py, router.py, client.py
├── crews/         CrewAI crews — l1_crew.py, l2_crew.py, l3_crew.py
├── graph/         LangGraph — nodes.py, workflow.py, routing.py, state.py, tools.py
├── rag/           ChromaDB — retriever.py, vectorstore.py, embeddings.py, loader.py
├── services/      Business logic — incident_service.py, auth_service.py, ...
├── database/      SQLAlchemy — models.py, repository.py, connection.py
└── config.py      Pydantic Settings (loaded from .env)

web/                   Next.js 16 frontend (App Router, Tailwind v4)
├── src/app/           Pages: login, dashboard, incidents, admin/* and API route handlers
├── src/components/    UI primitives, app shell, charts, incident views
└── src/lib/           Backend client, session/cookie helpers, types

frontend/              Legacy Streamlit UI (no longer started by run.py; safe to delete)

tests/
├── test_mcp_server.py   MCP tool registry + endpoint tests
├── test_a2a.py          A2A schema + agent card tests
├── test_crews.py        CrewAI crew runner tests
└── test_tools.py        MCP registry + MCPClient integration tests
```

---

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20.9+ (for the Next.js frontend)
- Anthropic API key (or local Ollama with `llama3.2`)

### Installation

```bash
# 1. Clone and navigate
git clone <repo-url>
cd AI-Incident-Management

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — set ANTHROPIC_API_KEY at minimum

# 5. Install frontend dependencies and configure it
cd web
npm install
cp .env.example .env.local      # BACKEND_URL defaults to http://127.0.0.1:8000
cd ..
```

### Database & Knowledge Base Setup

```bash
# Initialize SQLite database
python run.py init-db

# Set admin password interactively
python run.py setup-admin

# Build ChromaDB vector store from knowledge base (CSV files in data/)
python run.py init-rag
```

### Starting the Application

Each service runs in its own terminal:

```bash
# Terminal 1 — FastAPI backend (port 8000)
python run.py backend

# Terminal 2 — MCP server standalone (port 8001) [optional — also mounted at /mcp on port 8000]
python run.py mcp-server

# Terminal 3 — Next.js frontend (port 3000)
python run.py frontend          # dev mode
python run.py frontend-prod     # production build + start
```

Open **http://127.0.0.1:3000** in your browser.

### Running Tests

```bash
python run.py test

# Or run specific test files
python -m pytest tests/test_mcp_server.py tests/test_a2a.py tests/test_crews.py tests/test_tools.py -v
```

---

## API Endpoints

### Authentication
| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Register new user |
| POST | `/auth/login` | Login, get JWT token |
| GET | `/auth/me` | Current user info |

### Incidents
| Method | Path | Description |
|--------|------|-------------|
| POST | `/incidents` | Create incident + run L1 workflow |
| POST | `/incidents/{thread_id}/resume` | Resume after user input |
| GET | `/incidents/history` | User's incident history |
| GET | `/incidents/{incident_id}` | Incident detail |

### MCP Tools (Model Context Protocol)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/mcp/tools/list` | List all 5 registered MCP tools |
| POST | `/mcp/tools/call` | Call a tool by name + arguments |
| GET | `/mcp/health` | MCP router health check |

### A2A Agents
| Method | Path | Description |
|--------|------|-------------|
| GET | `/agents` | List all 3 AgentCards |
| GET | `/agents/{agent_id}` | Single AgentCard descriptor |
| POST | `/agents/{agent_id}/tasks` | Submit A2A task to agent |

### Admin
| Method | Path | Description |
|--------|------|-------------|
| GET | `/admin/dashboard` | Dashboard stats |
| GET | `/admin/incidents` | All incidents (paginated) |
| GET | `/admin/handoffs` | Human handoff queue |
| GET | `/admin/analytics` | Resolution analytics |
| GET | `/system/health` | Full system health |

---

## Environment Variables

See [`.env.example`](.env.example) for the complete list. Key variables:

```bash
# LLM
ANTHROPIC_API_KEY=your-anthropic-api-key-here
LLM_MODEL=claude-sonnet-4-5

# MCP Server
MCP_SERVER_URL=http://127.0.0.1:8001

# A2A
A2A_BASE_URL=http://127.0.0.1:8000

# CrewAI
CREWAI_VERBOSE=false

# Security (generate with: python -c "import secrets; print(secrets.token_hex(32))")
SECRET_KEY=change-this-to-a-secure-random-string
```

---

## MCP Tool Reference

| Tool | Required Args | Description |
|------|---------------|-------------|
| `search_knowledge_base` | `query` | Semantic ChromaDB search over 46k+ ITSM incidents |
| `create_incident` | `user_id`, `query`, `incident_id`, `thread_id` | Create new SQLite incident record |
| `get_incident_status` | `incident_id` | Fetch status + metadata |
| `escalate_incident` | `incident_id` | Mark ESCALATED, record reason |
| `list_handoffs` | — | Return pending human handoff queue |

---

## Security

- All services bind to `127.0.0.1` — never `0.0.0.0`
- JWT Bearer authentication on all protected endpoints
- Passwords hashed with bcrypt
- Secrets loaded from environment variables — never hardcoded
- Role-based access control (user / admin)
- Data isolation: users can only access their own incidents
