# AI Incident Management — Complete Project Documentation

> **Version:** 2.0 (A2A Active Agent-to-Agent Communication Layer)
> **Last Updated:** 2025

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Framework Roles & Responsibilities](#3-framework-roles--responsibilities)
4. [LangGraph Workflow](#4-langgraph-workflow)
5. [A2A — Agent-to-Agent Protocol](#5-a2a--agent-to-agent-protocol)
6. [MCP — Model Context Protocol (Tool Layer)](#6-mcp--model-context-protocol-tool-layer)
7. [CrewAI — Reasoning Engine](#7-crewai--reasoning-engine)
8. [ChromaDB — Vector Knowledge Store](#8-chromadb--vector-knowledge-store)
9. [SQLite — Structured Persistence](#9-sqlite--structured-persistence)
10. [Streamlit Frontend](#10-streamlit-frontend)
11. [FastAPI Backend](#11-fastapi-backend)
12. [LLM Configuration (Google Gemini)](#12-llm-configuration-google-gemini)
13. [Security](#13-security)
14. [Running the Application](#14-running-the-application)
15. [Testing](#15-testing)
16. [API Reference](#16-api-reference)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. Overview

The AI Incident Management system is an enterprise-grade platform that automates IT incident resolution through a four-layer architecture. It provides multi-tiered support — Level 1 (basic), Level 2 (specialist), Level 3 (expert) — with automatic escalation and human handoff when AI cannot resolve an issue.

**Key architectural principle:** Each framework has a single, non-overlapping responsibility.

```
LangGraph = orchestration ("What happens next?")
A2A       = agent-to-agent delegation ("Which agent should act?")
CrewAI    = reasoning ("How should I reason?")
MCP       = tools/capabilities ("Which capability do I need?")
```

---

## 2. Architecture

```
                         USER
                           │
                           ▼
                     Streamlit UI (8501)
                           │
                           ▼
                        FastAPI (8000)
                 REST API + A2A routes + MCP routes
                           │
                           ▼
                    IncidentService
                    (state persistence)
                           │
                           ▼
                      LangGraph
                   Workflow/State (checkpointed)
                           │
                ┌──────────┴──────────┐
                ▼                     ▼
           RAG Node (MCP)      Routing Decisions
           ↓ search_knowledge_base → ChromaDB   LangGraph decides routing
                │                                 │
                ▼                                 ▼
           A2A Client ─── TaskRequest ───► POST /agents/{id}/tasks
                │                   ▲
                ▼                   │
            L1 Agent ◄──────────────┘
                │ CrewAI L1 Crew
                │ LLM (Gemini)
                │
          Need a tool?
                ▼
           MCP Client ─── POST /mcp/tools/call
                │
        ┌───────┼──────────────────┐
        ▼       ▼                  ▼
    RAG      SQLite            RAG
    ↓        ↓                  ↓
  ChromaDB  create_incident   search_knowledge_base
            get_incident_status
            escalate_incident
            list_handoffs


  If L1 cannot resolve:
  LangGraph → A2A → L2 Agent → CrewAI L2 → MCP tools if needed → TaskResponse → LangGraph

  If L2 cannot resolve:
  LangGraph → A2A → L3 Agent → CrewAI L3 → MCP tools if needed → TaskResponse → LangGraph

  If L3 cannot resolve:
  L3 → Human Handoff → SQLite
```

---

## 3. Framework Roles & Responsibilities

### LangGraph — Workflow Orchestration

**What it does:**
- Manages `IncidentState` (the complete conversation state)
- Controls the workflow lifecycle: RAG → L1 → Diagnostics → L2 → L3 → Resolution/Handoff
- Makes routing decisions (which tier to escalate to)
- Handles checkpointing via `MemorySaver`
- Manages human-in-the-loop (pause for user verification, resume)
- Persists final state to SQLite

**What it does NOT do:**
- Does NOT call CrewAI crews directly
- Does NOT call tools (no `@tool`, no `ToolNode`, no `llm.bind_tools()`)
- Does NOT directly access ChromaDB or SQLite

**Key files:** `backend/graph/workflow.py`, `backend/graph/nodes.py`, `backend/graph/routing.py`, `backend/graph/state.py`

### A2A — Agent-to-Agent Delegation

**What it does:**
- Provides AgentCard discovery (`GET /agents`, `GET /agents/{id}`)
- Routes task requests to the correct agent (`POST /agents/{id}/tasks`)
- Dispatches tasks to CrewAI crew runners
- Propagates full context and delegation chain metadata
- Enforces delegation safety (no infinite loops: L1→L2→L3 max)

**What it does NOT do:**
- Does NOT execute tools or access databases
- Does NOT make reasoning decisions

**Key files:** `backend/a2a/client.py`, `backend/a2a/router.py`, `backend/a2a/schemas.py`, `backend/a2a/agent_cards.py`

### CrewAI — Reasoning Engine

**What it does:**
- L1 Crew: Basic first-response troubleshooting steps
- L2 Crew: Specialist root-cause analysis using diagnostic Q&A
- L3 Crew: Expert-level analysis, hardware/infrastructure diagnosis
- Receives RAG context (already fetched by LangGraph's `rag_node`) and produces structured JSON output

**What it does NOT do:**
- Does NOT directly access ChromaDB, SQLite, or MCP
- Does NOT make routing decisions — that's LangGraph's job
- Does NOT delegate to other agents — that's A2A's job

**Key files:** `backend/crews/l1_crew.py`, `backend/crews/l2_crew.py`, `backend/crews/l3_crew.py`

### MCP — Model Context Protocol (Tool Layer)

**What it does:**
- Single source of truth for all tool execution
- 5 registered tools: `search_knowledge_base`, `create_incident`, `get_incident_status`, `escalate_incident`, `list_handoffs`
- Routes `search_knowledge_base` → ChromaDB (RAG)
- Routes `create_incident`, `get_incident_status`, `escalate_incident`, `list_handoffs` → SQLite
- Accessible via HTTP (`POST /mcp/tools/call`) or standalone server (port 8001)

**What it does NOT do:**
- Does NOT handle agent-to-agent delegation (that's A2A)
- Does NOT orchestrate workflows (that's LangGraph)

**Key files:** `backend/mcp_server/tools.py`, `backend/mcp_server/router.py`, `backend/mcp_server/client.py`, `backend/graph/tools.py` (registry reference only)

---

## 4. LangGraph Workflow

The LangGraph workflow is a stateful graph with the following nodes and edges:

```
rag → l1_resolution → [route_after_l1_verification]
                                    ├── YES → generate_final_response → persist_incident → END
                                    ├── NO  → diagnostics → routing_decision → [route_after_routing_decision]
                                    │                                       ├── L2 → l2_resolution → [route_after_l2_verification]
                                    │                                       │                     ├── YES → generate_final_response
                                    │                                       │                     ├── NO  → l3_resolution → [route_after_l3_verification]
                                    │                                       │                                          ├── YES → generate_final_response
                                    │                                       │                                          └── NO  → human_handoff
                                    │                                       ├── MORE_DIAGNOSTICS → diagnostics (max 3 rounds)
                                    │                                       └── HUMAN_HANDOFF → human_handoff
                                    └── None → END (await user input)
```

**Human-in-the-loop:** After each resolution tier (L1, L2, L3), the workflow pauses and asks the user "Did these steps resolve your issue?" The workflow is resumed via `/incidents/{thread_id}/resume` when the user responds.

**Checkpointing:** Uses `MemorySaver` for in-session checkpointing. State is also persisted to SQLite after each workflow step, enabling cross-restart resume.

**Key files:** `backend/graph/workflow.py`, `backend/graph/nodes.py`, `backend/graph/routing.py`, `backend/graph/state.py`

### IncidentState Schema

The `IncidentState` TypedDict contains all fields that flow through the graph:

| Field | Type | Description |
|-------|------|-------------|
| `query` | str | The user's original incident description |
| `incident_id` | str | UUID for the incident |
| `thread_id` | str | LangGraph thread ID (for checkpointing) |
| `user_id` | int | Authenticated user ID |
| `retrieved_documents` | List[Dict] | Documents from RAG retrieval |
| `context` | str | Formatted RAG context string |
| `l1_resolution` | Dict | L1 CrewAI output (root_cause_hypothesis, confidence, resolution_steps) |
| `l2_analysis` | Dict | L2 CrewAI output (root_cause_analysis, confidence, resolution_steps) |
| `l3_analysis` | Dict | L3 CrewAI output (root_cause, confidence, recommended_actions, human_handoff_required) |
| `user_resolved` | Optional[bool] | User's answer to L1 verification |
| `l2_resolved` | Optional[bool] | User's answer to L2 verification |
| `l3_resolved` | Optional[bool] | User's answer to L3 verification |
| `diagnostic_questions` | List[Dict] | Questions asked during diagnostics |
| `diagnostic_answers` | List[Dict] | User's answers to diagnostic questions |
| `routing_decision` | str | "L2", "MORE_DIAGNOSTICS", or "HUMAN_HANDOFF" |
| `human_handoff` | bool | True if escalated to human |
| `final_response` | str | Final response shown to user |
| `status` | str | "IN_PROGRESS", "RESOLVED", "ESCALATED" |
| `resolution_level` | str | "L1", "L2", "L3", "HUMAN_HANDOFF" |

---

## 5. A2A — Agent-to-Agent Protocol

A2A is implemented as a lightweight HTTP-based protocol for agent-to-agent task delegation. It is **not** Google's full A2A framework — it implements the core concepts: AgentCards, TaskRequest, TaskResponse, and discovery.

### AgentCards

Three agent cards are registered:

- **`l1_agent`** — Level 1 IT Support Agent. Basic troubleshooting using RAG context. Skills: `basic_troubleshooting`, `rag_search`.
- **`l2_agent`** — Level 2 IT Support Specialist. Specialist root-cause analysis using diagnostic Q&A. Skills: `specialist_analysis`, `diagnostic_interpretation`.
- **`l3_agent`** — Level 3 IT Expert. Expert-level analysis for complex unresolved incidents. Skills: `expert_analysis`, `human_handoff_decision`.

Each AgentCard contains:
- `id`, `name`, `description`, `version`, `url` (task endpoint)
- `capabilities` (streaming, push_notifications, state_transition_history)
- `skills` (list of AgentSkill with id, name, description, input_modes, output_modes, tags)
- `provider`, `input_modes`, `output_modes`

### A2A Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/agents` | List all AgentCards |
| GET | `/agents/{agent_id}` | Get a single AgentCard |
| POST | `/agents/{agent_id}/tasks` | Submit a TaskRequest to an agent |

### TaskRequest Schema

```json
{
  "id": "task-uuid",
  "agent_id": "l2_agent",
  "input": "Investigate unresolved VPN authentication failure",
  "context": {
    "incident_id": "INC123",
    "query": "VPN is not connecting",
    "l1_resolution": {...},
    "diagnostic_questions": [...],
    "diagnostic_answers": [...],
    "routing_reason": "..."
  },
  "metadata": {
    "source_agent": "l1_agent",
    "target_agent": "l2_agent",
    "resolution_level": "L1",
    "delegation_count": 1
  }
}
```

### TaskResponse Schema

```json
{
  "id": "task-uuid",
  "agent_id": "l2_agent",
  "status": "completed",
  "output": { "root_cause_analysis": "...", "confidence": 0.75, ... },
  "error": null,
  "metadata": { "source_agent": "l1_agent", "target_agent": "l2_agent", ... }
}
```

### A2A Client

The `A2AClient` provides:
- `discover_agent(agent_id)` — Look up an agent from the registry (or HTTP fallback)
- `send_task(agent_card, task)` — Send a TaskRequest to a specific agent card
- `send_task_by_id(agent_id, input, context, metadata)` — Discover + send
- `send_task_sync()` / `send_task_by_id_sync()` — Synchronous wrappers for use in sync LangGraph nodes

The client uses `asyncio` with `ThreadPoolExecutor` fallback to handle async HTTP calls from synchronous contexts.

### Delegation Safety

The A2A router enforces delegation safety to prevent infinite loops:

- **`MAX_DELEGATION_COUNT = 2`** — Maximum delegation chain depth (L1→L2→L3 = 2 hops)
- **Progressive chain only** — L1→L2→L3 is the only allowed escalation path. Backwards delegation (L2→L1, L3→L2) returns `INVALID_DELEGATION`
- **Excessive count** — `delegation_count > 2` returns `MAX_DELEGATION_EXCEEDED`

### How A2A Delegation Works (Runtime Flow)

```
1. LangGraph node (e.g., l2_resolution_node) calls _send_a2a_task("l2_agent", ...)
2. _send_a2a_task creates A2AClient and calls send_task_by_id_sync()
3. send_task_by_id_sync discovers the agent via AGENT_REGISTRY
4. Builds a TaskRequest with full incident context + delegation metadata
5. POSTs to http://127.0.0.1:8000/agents/l2_agent/tasks
6. A2A Router validates delegation safety (_validate_delegation)
7. A2A Router calls _dispatch_to_crew("l2_agent", task)
8. _dispatch_to_crew calls run_l2_crew(context)
9. CrewAI L2 Crew runs with the context, uses LLM (Gemini)
10. CrewAI L2 Crew may call MCP tools (e.g., search_knowledge_base)
11. TaskResponse is returned to the A2AClient
12. _send_a2a_task extracts the output dict
13. LangGraph node updates IncidentState with the result
```

### Logging

All A2A operations are logged with the `[A2A]` prefix:
```
[A2A] LangGraph → L1: Delegating to L1 Agent via A2A
[A2A] Task task-abc123 received for agent 'l1_agent'
[A2A] Agent 'l1_agent' completed task task-abc123
[A2A] L1 → L2: Delegating to L2 Agent via A2A
[A2A] Delegation blocked: agent='l1_agent' task='task-xyz' reason=INVALID_DELEGATION
```

---

## 6. MCP — Model Context Protocol (Tool Layer)

MCP is the **single source of truth for all operational tool calls**. LangGraph nodes and CrewAI crews never access databases or vector stores directly — all tool calls route through the MCP client → MCP server.

### The 5 MCP Tools

| Tool | Arguments | Returns | Backend |
|------|-----------|---------|---------|
| `search_knowledge_base` | `query` (str), `k` (int, default 5) | `{results, context, count}` | ChromaDB |
| `create_incident` | `user_id` (int), `query` (str), `incident_id` (str), `thread_id` (str) | `{incident_id, thread_id, status, created}` | SQLite |
| `get_incident_status` | `incident_id` (str) | `{incident_id, status, resolution_level, ...}` | SQLite |
| `escalate_incident` | `incident_id` (str), `reason` (str) | `{incident_id, escalated, reason}` | SQLite |
| `list_handoffs` | `limit` (int, default 20), `resolved` (bool, default False) | `{handoffs, count}` | SQLite |

### MCP Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/mcp/tools/list` | List all registered tools |
| POST | `/mcp/tools/call` | Call a named tool with arguments |
| GET | `/mcp/health` | Health check |

A standalone MCP server is also available on port 8001 (`python run.py mcp-server`).

### MCP Call Chain

```
LangGraph node (e.g., rag_node)
  → _call_mcp_tool("search_knowledge_base", {"query": ...})
    → MCPClient.call_tool_sync()
      → POST /mcp/tools/call {name: "search_knowledge_base", arguments: {...}}
        → MCP Router (backend/mcp_server/router.py)
          → tools.search_knowledge_base()
            → backend/rag/retriever.py:retrieve_documents()
              → ChromaDB vector store
```

### How CrewAI Uses MCP

When a CrewAI crew needs a tool, it does **not** use `@tool` or `bind_tools`. Instead, the crew runner calls MCP directly:

```
CrewAI L1 Crew (run_l1_crew)
  → MCPClient.call_tool_sync("search_knowledge_base", {"query": ...})
    → MCP Server → search_knowledge_base → ChromaDB
```

### Logging

All MCP operations are logged with the `[MCP]` prefix:
```
[MCP] Calling tool: search_knowledge_base | args: {'query': 'VPN issue', 'k': 6}
[MCP] search_knowledge_base: 6 results for 'VPN issue...'
[MCP] Tool response received for: search_knowledge_base
```

---

## 7. CrewAI — Reasoning Engine

Three CrewAI crews handle reasoning at each support tier. Each crew is a single `Agent + Task + Crew` with `Process.sequential`.

### L1 Crew (`backend/crews/l1_crew.py`)

- **Role:** Level 1 IT Support Specialist
- **Input:** `query`, `context` (RAG text)
- **Output schema:** `root_cause_hypothesis`, `confidence`, `resolution_steps`, `verification_steps`, `summary`
- **Prompt:** `L1_SYSTEM_PROMPT` / `L1_USER_PROMPT`
- **LLM config:** `google/gemini/gemini-2.0-flash` (or OpenAI/Ollama fallback)

### L2 Crew (`backend/crews/l2_crew.py`)

- **Role:** Level 2 IT Support Specialist
- **Input:** `query`, `context` (RAG), `l1_summary`, `diagnostic_qa`, `routing_reason`
- **Output schema:** `root_cause_analysis`, `confidence`, `resolution_steps`, `verification_steps`, `summary`
- **Prompt:** `L2_SYSTEM_PROMPT` / `L2_USER_PROMPT`
- Receives full L1 analysis and diagnostic Q&A via the A2A TaskRequest context

### L3 Crew (`backend/crews/l3_crew.py`)

- **Role:** Level 3 IT Expert and Senior Engineer
- **Input:** `query`, `context` (RAG), `l1_summary`, `diagnostic_qa`, `l2_summary`
- **Output schema:** `root_cause`, `confidence`, `advanced_diagnostics`, `recommended_actions`, `verification_steps`, `human_handoff_required`, `human_handoff_reason`, `summary`
- **Prompt:** `L3_SYSTEM_PROMPT` / `L3_USER_PROMPT`
- Receives accumulated context from L1 and L2

### Error Handling

Each crew has a fallback result (hardcoded JSON) that is returned if the LLM or CrewAI framework fails. This ensures the workflow always produces a structured response.

### CrewAI LLM Configuration

CrewAI uses a string-based LLM config:
- Google: `google/gemini/gemini-2.0-flash`
- OpenAI fallback: `openai/gpt-4o-mini`
- Ollama fallback: `ollama/llama3.2`

---

## 8. ChromaDB — Vector Knowledge Store

ChromaDB stores ~46,000 ITSM incident records as vector embeddings for semantic search.

### Components

- **`backend/rag/embeddings.py`** — Factory for embedding models. Primary: `GoogleGenerativeAIEmbeddings` (`text-embedding-004`). Fallbacks: OpenAI, then local HuggingFace.
- **`backend/rag/vectorstore.py`** — Manages the ChromaDB instance. Loads existing DB or rebuilds from knowledge base documents.
- **`backend/rag/retriever.py`** — Provides `retrieve_documents()` and `format_context()` functions.
- **`backend/rag/loader.py`** — Loads knowledge base documents from CSV files.

### How RAG Works in the Workflow

1. `rag_node` in LangGraph calls `_call_mcp_tool("search_knowledge_base", {"query": ..., "k": 6})`
2. MCP server's `search_knowledge_base` tool calls `retrieve_documents()`
3. `retrieve_documents()` calls `vectorstore.similarity_search(query, k=6)`
4. Results are formatted into a context string and returned to the LangGraph state
5. This RAG context is passed to the L1 agent via the A2A TaskRequest

The RAG context is fetched **before** L1 delegation and propagated through L1→L2→L3 via the TaskRequest context dict.

---

## 9. SQLite — Structured Persistence

SQLite stores incidents, users, and human handoffs.

### Database Models (`backend/database/models.py`)

| Model | Table | Description |
|-------|-------|-------------|
| `User` | users | id, username, email, password_hash, role, is_active |
| `Incident` | incidents | Full incident state snapshot (all resolution fields, conversation history, etc.) |
| `HumanHandoff` | handoffs | Escalated incidents requiring human intervention |

### Key Operations (`backend/database/repository.py`)

- `create_incident` — Create new incident record
- `get_incident_by_id` — Fetch by UUID
- `get_incident_by_thread` — Fetch by LangGraph thread_id
- `update_incident` — Update any fields on an incident
- `create_handoff` — Create a human handoff record
- `get_handoffs` — List handoffs (pending or resolved)

### Persistence Flow

After each workflow step, the `persist_incident_node` saves the complete state to SQLite:
- `l1_resolution`, `l2_analysis`, `l3_analysis` — all resolution data
- `diagnostic_questions`, `diagnostic_answers` — full diagnostic Q&A
- `conversation_history` — all messages
- If `human_handoff=True`, a `HumanHandoff` record is also created

---

## 10. Streamlit Frontend

The frontend provides a web UI with authentication-aware pages.

### Pages

- **User Dashboard** (`/dashboard`) — List user's incidents, resume in-progress ones
- **New Incident** (`/`) — Submit a new incident query
- **Incident Chat** (`/incident/{thread_id}`) — Full conversation view with verification buttons and diagnostic Q&A
- **System Health** (`/system`) — Backend/MCP/ChromaDB/LLM health status
- **Admin Dashboard** (`/admin`) — Incident analytics, handoff queue, user management
- **Frameworks** (`/_frameworks`) — Architecture documentation page
- **Evaluation** (`/_evaluation`) — Run DeepEval evaluations

### Components

- `sidebar.py` — Navigation with auth-aware menu
- `chat.py` — Conversation display with message roles
- `metric_card.py` — Reusable metric display cards
- `charts.py` — Analytics charts using Plotly

### State Management

The frontend uses `utils/session.py` for session state and `utils/api.py` for backend API calls. It stores the JWT token in browser session state and sends it as a Bearer token with all requests.

---

## 11. FastAPI Backend

The FastAPI app serves three types of routes:

### REST API Routes
- `/auth/*` — Registration, login, user info
- `/incidents/*` — Create incident, resume with user input, history, detail
- `/admin/*` — Dashboard stats, incident listing, handoff queue, analytics
- `/evaluation/*` — Run and fetch evaluation results
- `/system/health` — Detailed system health

### MCP Routes (mounted at `/mcp`)
- `GET /mcp/tools/list`
- `POST /mcp/tools/call`
- `GET /mcp/health`

### A2A Routes (mounted at `/agents`)
- `GET /agents`
- `GET /agents/{agent_id}`
- `POST /agents/{agent_id}/tasks`

### Incident Service (`backend/services/incident_service.py`)

The `IncidentService` bridges FastAPI and LangGraph:

1. **`create_new_incident()`** — Creates a DB record, builds initial state, runs the workflow via `workflow.stream()` until the first pause (after L1, awaiting user verification)
2. **`resume_incident()`** — Restores state from DB (or MemorySaver), applies user input (verification answer or diagnostic answer), pushes state via `update_state()`, resumes streaming

---

## 12. LLM Configuration (Google Gemini)

The application uses **Google Gemini** as the primary LLM provider, with OpenAI and Ollama as fallbacks.

### Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `google` | Provider: google, openai, azure, ollama |
| `GOOGLE_API_KEY` | (empty) | Google Gemini API key |
| `LLM_MODEL` | `gemini-2.0-flash` | Gemini model name |
| `OPENAI_API_KEY` | (empty) | OpenAI key (fallback) |
| `EMBEDDING_PROVIDER` | `google` | Embedding provider |
| `EMBEDDING_MODEL` | `text-embedding-004` | Google embedding model |
| `CREWAI_VERBOSE` | `false` | Verbose CrewAI output |

### How LLM is Used

1. **Routing Decision Node:** `_get_llm()` returns `ChatGoogleGenerativeAI` (via `langchain_google_genai`), called with `SystemMessage` + `HumanMessage`, parses JSON response
2. **Diagnostics Node:** Same `_get_llm()` for generating diagnostic questions
3. **CrewAI Crews:** Uses CrewAI's native LLM config string `google/gemini/gemini-2.0-flash`
4. **Embeddings:** `GoogleGenerativeAIEmbeddings` with `text-embedding-004`

### Fallback Chain

If `GOOGLE_API_KEY` is not set:
1. Try `OPENAI_API_KEY` → `ChatOpenAI` / OpenAI embeddings
2. Try local → `ChatOllama` / `HuggingFaceEmbeddings`
3. Raise error if no LLM is configured

---

## 13. Security

- **All services bind to `127.0.0.1`** — Never `0.0.0.0`
- **JWT Bearer authentication** on all protected endpoints
- **Passwords hashed** with bcrypt via `passlib`
- **Secrets** loaded from environment variables via `.env` — never hardcoded
- **Role-based access control** — `user` and `admin` roles
- **Data isolation** — Users can only access their own incidents (403 on cross-access)
- **Structured logging** — No sensitive data (passwords, tokens, PII) in logs
- **`.gitignore`** excludes `.env` from version control

---

## 14. Running the Application

### Prerequisites
- Python 3.12+
- Google Gemini API key (or OpenAI key as fallback)

### Setup

```bash
# 1. Clone and navigate
git clone <repo-url>
cd AI-Incident-Management

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate      # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — set GOOGLE_API_KEY to your Gemini API key

# 5. Initialize database and knowledge base
python run.py init-db
python run.py setup-admin      # Set admin password interactively
python run.py init-rag         # Build ChromaDB vector store
```

### Running

```bash
# Terminal 1 — FastAPI backend (port 8000)
python run.py backend

# Terminal 2 — MCP server standalone (port 8001) [optional]
python run.py mcp-server

# Terminal 3 — Streamlit frontend (port 8501)
python run.py frontend
```

Open **http://127.0.0.1:8501** in your browser.

---

## 15. Testing

```bash
# Run all tests
python run.py test

# Or run specific test files
python -m pytest tests/test_a2a.py tests/test_a2a_delegation.py -v
python -m pytest tests/test_mcp_server.py tests/test_tools.py -v
python -m pytest tests/test_crews.py tests/test_memory.py tests/test_workflow.py -v
```

### Test Coverage

| Test File | Tests | What it covers |
|-----------|-------|----------------|
| `test_a2a.py` | 31 | A2A schemas, agent cards, router endpoints, delegation guards |
| `test_a2a_delegation.py` | 18 | LangGraph nodes delegate via A2A (not direct crew calls), context propagation, fallback |
| `test_crews.py` | 6 | CrewAI crew runners return correct schemas, fallback on exception |
| `test_mcp_server.py` | 11 | MCP tool registry, endpoints, error handling |
| `test_tools.py` | 10 | MCP tool registry has no `@tool`/`ToolNode`, MCPClient dispatch |
| `test_memory.py` | 8 | State build, restore, verification routing, isolation |
| `test_workflow.py` | 12 | LangGraph routing logic for all tiers |
| `test_incidents.py` | — | Integration tests (requires DB) |
| `test_auth.py` | — | Authentication tests (requires DB) |
| `test_evaluation.py` | — | Evaluation tests (requires DB) |

---

## 16. API Reference

### Authentication

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Register new user (`username`, `email`, `password`) |
| POST | `/auth/login` | Login, get JWT token |
| GET | `/auth/me` | Current user info |

### Incidents

| Method | Path | Description |
|--------|------|-------------|
| POST | `/incidents` | Create incident + run L1 workflow (`query`) |
| POST | `/incidents/{thread_id}/resume` | Resume with user input (`user_input`, `input_type`) |
| GET | `/incidents/history` | User's incident history |
| GET | `/incidents/{incident_id}` | Incident detail |

### MCP Tools

| Method | Path | Description |
|--------|------|-------------|
| GET | `/mcp/tools/list` | List all 5 MCP tools |
| POST | `/mcp/tools/call` | Call a tool (`name`, `arguments`) |
| GET | `/mcp/health` | MCP health check |

### A2A Agents

| Method | Path | Description |
|--------|------|-------------|
| GET | `/agents` | List all 3 AgentCards |
| GET | `/agents/{agent_id}` | Get AgentCard |
| POST | `/agents/{agent_id}/tasks` | Submit TaskRequest |

### Admin

| Method | Path | Description |
|--------|------|-------------|
| GET | `/admin/dashboard` | Dashboard stats |
| GET | `/admin/incidents` | All incidents |
| GET | `/admin/handoffs` | Human handoff queue |
| GET | `/admin/analytics` | Resolution analytics |
| GET | `/system/health` | Full system health |

---

## 17. Troubleshooting

### "No LLM configured"
Ensure `GOOGLE_API_KEY` is set in `.env`. Alternatively, set `OPENAI_API_KEY` or run with local Ollama.

### ChromaDB empty or slow
Run `python run.py init-rag` to rebuild the vector store from the knowledge base CSV files in `data/`.

### A2A delegation failing
Check that the FastAPI backend is running on `http://127.0.0.1:8000` (the A2A base URL). The A2A client sends HTTP requests to this server to delegate tasks.

### MCP tools unavailable
Ensure the MCP server is running (either mounted on port 8000 or standalone on port 8001). The LangGraph nodes call `POST /mcp/tools/call` to execute tools.

### Tests failing
Run `python -m pytest tests/ -v --ignore=tests/test_incidents.py --ignore=tests/test_auth.py` for unit tests that don't require DB setup. Integration tests (`test_incidents.py`, `test_auth.py`, `test_evaluation.py`) require a running database.
