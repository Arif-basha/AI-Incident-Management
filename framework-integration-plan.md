# Framework Integration Plan — AI Incident Management

## Top-Level Overview

**Goal:** Enhance the existing AI Incident Management system by integrating five additional frameworks and patterns:
1. **MCP (Model Context Protocol)** — A separate FastAPI-based MCP server (port 8001) that exposes incident-domain tools over a standardised protocol, called by LangGraph nodes via an MCP client.
2. **A2A (Agent-to-Agent)** — Google's A2A protocol: each of L1, L2, L3 gets an `AgentCard` JSON descriptor; agents formally discover and delegate tasks to each other instead of being hardcoded routing edges.
3. **CrewAI** — Replace the raw `ChatOpenAI` / `ChatOllama` LLM calls inside L1, L2, and L3 nodes with dedicated single-agent `Crew` instances. LangGraph remains the workflow orchestrator; CrewAI handles the reasoning step inside each node.
4. **LangGraph Tool Nodes** — Expose RAG search, DB lookup, escalation trigger, diagnostics Q&A store, and handoff creator as `@tool`-decorated functions bound to a LangGraph `ToolNode`, called by the agent graph.
5. **FastAPI** — Already present; minor additions: mount the MCP server routes, add A2A AgentCard discovery endpoints, and add an `/mcp` router to the existing main FastAPI app.

**Non-goals:**
- Replacing the Streamlit frontend.
- Replacing SQLite or ChromaDB.
- Changing authentication / user management.
- Changing the evaluation (DeepEval) subsystem.

**Approach:** Incremental — each sub-task produces a working, self-contained change. The LangGraph workflow remains the top-level orchestrator throughout; all other frameworks slot in as enhancements to existing nodes.

---

## Architecture Overview

```
Streamlit UI
    │
    ▼
FastAPI (port 8000)  ◄─── existing + A2A AgentCard endpoints + /mcp router
    │
    ▼
IncidentService
    │
    ▼
LangGraph Workflow (orchestrator — unchanged topology)
    │
    ├── RAG Node  ──────────────────► MCP Client ──► MCP Server (port 8001)
    │                                                   ├── search_knowledge_base
    │                                                   ├── create_incident
    │                                                   ├── get_incident_status
    │                                                   ├── escalate_incident
    │                                                   └── list_handoffs
    │
    ├── L1 Node  ──► CrewAI Agent (L1Crew) ◄── A2A AgentCard /agents/l1
    ├── L2 Node  ──► CrewAI Agent (L2Crew) ◄── A2A AgentCard /agents/l2
    ├── L3 Node  ──► CrewAI Agent (L3Crew) ◄── A2A AgentCard /agents/l3
    │
    ├── Diagnostics Node ──► LangGraph ToolNode
    │                           ├── rag_search_tool
    │                           ├── incident_db_lookup_tool
    │                           ├── escalation_trigger_tool
    │                           ├── diagnostics_store_tool
    │                           └── handoff_creator_tool
    │
    └── Routing / Human Handoff / Final / Persist (unchanged)
```

---

## Sub-Tasks

---

### Sub-Task 1 — MCP Server (Standalone FastAPI App on Port 8001)

**Status:** `[ ] pending`

**Intent:**
Build a new `backend/mcp_server/` package that is a standalone FastAPI application implementing the Model Context Protocol. It exposes five tools as HTTP endpoints following the MCP spec (`POST /tools/call`, `GET /tools/list`). The LangGraph nodes will call this server via an `MCPClient` helper class.

**Expected Outcomes:**
- `backend/mcp_server/` directory with its own `app.py`, `tools.py`, and `client.py`.
- Running `uvicorn backend.mcp_server.app:app --port 8001` starts the MCP server independently.
- Five tools registered: `search_knowledge_base`, `create_incident`, `get_incident_status`, `escalate_incident`, `list_handoffs`.
- `MCPClient` class in `backend/mcp_server/client.py` that wraps `httpx.AsyncClient` and exposes `await client.call_tool(name, arguments)`.
- Unit tests for the MCP server endpoints in `tests/test_mcp_server.py`.
- MCP server is also mountable as a sub-application from the main FastAPI app via `/mcp` prefix.

**Todo List:**
1. Create `backend/mcp_server/__init__.py`.
2. Create `backend/mcp_server/tools.py` — define the five tool handler functions; each receives a typed dict of arguments and returns a result dict. Reuse `backend/rag/retriever.py` for `search_knowledge_base` and `backend/database/repository.py` for incident/handoff tools.
3. Create `backend/mcp_server/app.py` — FastAPI app with:
   - `GET /tools/list` returning a JSON list of MCP tool descriptors (name, description, inputSchema).
   - `POST /tools/call` accepting `{name, arguments}` and dispatching to the correct handler.
   - Bind to `127.0.0.1:8001`.
4. Create `backend/mcp_server/client.py` — `MCPClient` class using `httpx.AsyncClient` with a base URL of `http://127.0.0.1:8001`. Method: `async call_tool(name: str, arguments: dict) -> dict`.
5. Mount the MCP sub-application onto the main `backend/api/main.py` at prefix `/mcp` so it is also reachable on port 8000.
6. Add `MCP_SERVER_URL` to `backend/config.py` (default `http://127.0.0.1:8001`).
7. Add `uvicorn` start command for MCP server to `run.py`.
8. Write `tests/test_mcp_server.py` covering `tools/list` and one `tools/call` per tool.

**Relevant Context:**
- `backend/rag/retriever.py` — `retrieve_documents(query, k)` function to reuse in `search_knowledge_base`.
- `backend/database/repository.py` — CRUD functions for incidents and handoffs.
- `backend/api/main.py` — existing FastAPI lifespan, CORS, router mounting pattern.
- `backend/config.py` — `Settings` class using Pydantic `BaseSettings`.
- Security rule: bind to `127.0.0.1`, not `0.0.0.0`.

---

### Sub-Task 2 — A2A Agent Cards and Discovery Endpoints

**Status:** `[x] done`

**Intent:**
Implement Google's A2A protocol at the descriptor level. Each agent (L1, L2, L3) gets an `AgentCard` — a JSON document describing its capabilities, skills, and endpoint. Add FastAPI discovery endpoints (`GET /agents/l1`, `/agents/l2`, `/agents/l3`, `GET /agents`) to the main app. Add an `A2AClient` that agents use to delegate tasks to each other using the A2A task request/response format.

**Expected Outcomes:**
- New `backend/a2a/` package containing `agent_cards.py`, `schemas.py`, and `client.py`.
- Three `AgentCard` descriptors defined (L1, L2, L3) with fields: `id`, `name`, `description`, `version`, `skills[]`, `endpoint`, `inputModes`, `outputModes`.
- `GET /agents/{agent_id}` and `GET /agents` endpoints registered on the main FastAPI app.
- `A2AClient` class with `async send_task(agent_id, task_input, context)` that calls the agent's endpoint with an A2A-formatted task request and returns the response.
- A2A task schema: `TaskRequest {id, agentId, input, context, metadata}` and `TaskResponse {id, status, output, error}`.
- L2 node uses `A2AClient` to formally request analysis from L2 agent endpoint (instead of direct LLM call in isolation) — the endpoint simply wraps the CrewAI call.
- L3 node similarly uses A2A delegation.

**Todo List:**
1. Create `backend/a2a/__init__.py`.
2. Create `backend/a2a/schemas.py` — Pydantic models: `AgentCard`, `AgentSkill`, `TaskRequest`, `TaskResponse`.
3. Create `backend/a2a/agent_cards.py` — define `L1_AGENT_CARD`, `L2_AGENT_CARD`, `L3_AGENT_CARD` as `AgentCard` instances with capability descriptions matching the ITSM domain.
4. Create `backend/a2a/client.py` — `A2AClient` class: `async send_task(agent_card: AgentCard, task: TaskRequest) -> TaskResponse` using `httpx.AsyncClient`.
5. Create `backend/a2a/router.py` — FastAPI router with:
   - `GET /agents` — returns list of all agent cards.
   - `GET /agents/{agent_id}` — returns a single agent card.
   - `POST /agents/{agent_id}/tasks` — receives a `TaskRequest`, routes to the correct agent handler, returns `TaskResponse`. This is the A2A task endpoint each agent "listens" on.
6. Mount `backend/a2a/router.py` in `backend/api/main.py`.
7. Add agent endpoint base URLs to `backend/config.py`.
8. Write `tests/test_a2a.py` covering agent card retrieval and a mock task round-trip.

**Relevant Context:**
- `backend/api/main.py` — router mounting pattern.
- `backend/graph/nodes.py` — `l2_resolution_node` and `l3_resolution_node` will be updated in Sub-Task 3 to call via A2A.
- Google A2A spec: `AgentCard` must include `name`, `description`, `url`, `version`, `capabilities`, `skills`.

---

### Sub-Task 3 — CrewAI Agents for L1, L2, L3 Nodes

**Status:** `[x] done`

**Intent:**
Replace the raw `_call_llm_json()` calls inside `l1_resolution_node`, `l2_resolution_node`, and `l3_resolution_node` in `backend/graph/nodes.py` with dedicated single-agent CrewAI `Crew` instances. Each `Crew` has one `Agent` (with role, goal, backstory) and one `Task` (with description and expected_output). The `Crew` is kicked off with the incident context and its result is parsed back into the existing state dict format. LangGraph routing/state logic remains unchanged.

**Expected Outcomes:**
- New `backend/crews/` package with `l1_crew.py`, `l2_crew.py`, `l3_crew.py`, and `__init__.py`.
- Each crew file exports a single function: `run_l1_crew(context: dict) -> dict`, `run_l2_crew(context: dict) -> dict`, `run_l3_crew(context: dict) -> dict`.
- The returned dict matches the existing schema expected by LangGraph state (resolution steps, resolution summary, confidence, resolved boolean, etc.).
- `backend/graph/nodes.py` imports and calls these crew runners instead of `_call_llm_json()` for L1/L2/L3.
- Existing fallback behaviour (hardcoded response on failure) is preserved.
- `crewai` and `crewai-tools` added to `requirements.txt`.

**Todo List:**
1. Add `crewai>=0.80.0` and `crewai-tools>=0.14.0` to `requirements.txt`.
2. Create `backend/crews/__init__.py`.
3. Create `backend/crews/l1_crew.py`:
   - Define `Agent` with role `"L1 IT Support Specialist"`, goal `"Provide first-response troubleshooting steps"`, backstory from the existing L1 system prompt in `backend/graph/prompts.py`.
   - Define `Task` with description built from the incident query + RAG context.
   - Define `Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)`.
   - Export `run_l1_crew(state_context: dict) -> dict`.
4. Create `backend/crews/l2_crew.py` similarly using L2 system prompt context.
5. Create `backend/crews/l3_crew.py` similarly using L3 system prompt context.
6. Update `backend/graph/nodes.py`:
   - In `l1_resolution_node`: replace `_call_llm_json(...)` with `run_l1_crew(...)`.
   - In `l2_resolution_node`: replace `_call_llm_json(...)` with `run_l2_crew(...)` (crew is invoked via the A2A endpoint if calling remotely, or directly for local mode).
   - In `l3_resolution_node`: replace `_call_llm_json(...)` with `run_l3_crew(...)`.
7. Ensure output parsing handles both CrewAI string output (parse JSON from string) and dict output.
8. Write `tests/test_crews.py` with mocked LLM calls to validate input/output contracts.

**Relevant Context:**
- `backend/graph/nodes.py` — `l1_resolution_node`, `l2_resolution_node`, `l3_resolution_node`, `_call_llm_json()`, `_get_llm()`.
- `backend/graph/prompts.py` — `L1_SYSTEM_PROMPT`, `L2_SYSTEM_PROMPT`, `L3_SYSTEM_PROMPT` to reuse as `backstory` / `Task.description`.
- `backend/graph/state.py` — state fields each node must write back.
- CrewAI docs pattern: `Crew.kickoff(inputs={"key": "value"})` returns `CrewOutput`; use `.raw` attribute for string output.

---

### Sub-Task 4 — LangGraph Tool Nodes

**Status:** `[x] done`

**Intent:**
Expose five domain capabilities as `@tool`-decorated LangGraph-compatible functions, wrap them in a `ToolNode`, and bind them to an agent node so that the Diagnostics step can invoke tools explicitly via LangGraph's tool-calling pattern rather than hardcoded logic.

**Expected Outcomes:**
- New `backend/graph/tools.py` containing five `@tool` functions: `rag_search_tool`, `incident_db_lookup_tool`, `escalation_trigger_tool`, `diagnostics_store_tool`, `handoff_creator_tool`.
- A `TOOLS` list and a `ToolNode` exported from `backend/graph/tools.py`.
- The `backend/graph/workflow.py` graph updated to include the `ToolNode` and a tool-calling edge from the Diagnostics agent node.
- The Diagnostics node updated to be a `create_react_agent`-style node that binds the tool list and uses tool calls for RAG search and diagnostics storage.
- Existing state fields are preserved; tool outputs are written back into `IncidentState` correctly.

**Todo List:**
1. Create `backend/graph/tools.py`:
   - `rag_search_tool(query: str) -> str` — calls `backend/rag/retriever.retrieve_documents(query)`, returns formatted string.
   - `incident_db_lookup_tool(incident_id: str) -> str` — calls `backend/database/repository` to fetch incident by ID, returns JSON string.
   - `escalation_trigger_tool(incident_id: str, reason: str) -> str` — marks incident as ESCALATED, returns confirmation.
   - `diagnostics_store_tool(incident_id: str, question: str, answer: str) -> str` — appends a Q&A pair to the incident record.
   - `handoff_creator_tool(incident_id: str, summary: str, reason: str) -> str` — creates a HumanHandoff record, returns handoff ID.
   - Export `TOOLS = [rag_search_tool, ...]` and `TOOL_NODE = ToolNode(TOOLS)`.
2. Update `backend/graph/workflow.py`:
   - Add `"tools"` node using `TOOL_NODE`.
   - Add conditional edge from `"diagnostics"` node: if the node emitted tool calls → route to `"tools"` → route back to `"diagnostics"`; else → route to `"routing_decision"`.
3. Update `backend/graph/nodes.py` diagnostics node to bind tools to the LLM using `llm.bind_tools(TOOLS)` and emit `tool_calls` when it needs information.
4. Update `backend/graph/routing.py` to add the `should_use_tools` routing function.
5. Write `tests/test_tools.py` with mocked DB and RAG calls to validate each tool function.

**Relevant Context:**
- `backend/graph/workflow.py` — graph builder, `StateGraph`, node/edge registration.
- `backend/graph/nodes.py` — `diagnostics_node` current implementation.
- `backend/graph/routing.py` — `route_after_diagnostics` function.
- `backend/graph/state.py` — `IncidentState` fields.
- LangGraph pattern: `ToolNode` from `langgraph.prebuilt`, `tools_condition` for routing.

---

### Sub-Task 5 — FastAPI Wiring, Config Updates, and run.py Commands

**Status:** `[ ] pending`

**Intent:**
Wire together all newly created components into the existing FastAPI app and `run.py` CLI. Update `config.py` for new environment variables, update `requirements.txt` for all new packages, update `run.py` to add start commands for the MCP server, and ensure the main app properly mounts A2A and MCP routers. Also update `.env.example` to document new variables.

**Expected Outcomes:**
- `backend/api/main.py` mounts `/mcp` (MCP sub-app) and `/agents` (A2A router) without breaking existing routes.
- `backend/config.py` includes `mcp_server_url`, `a2a_base_url`, `crewai_verbose` settings.
- `requirements.txt` lists `crewai>=0.80.0`, `crewai-tools>=0.14.0`, `mcp>=1.9.0` (official MCP Python SDK), `httpx>=0.28.0`.
- `run.py` has a new `mcp-server` command that starts the MCP FastAPI app on port 8001.
- `.env.example` documents `MCP_SERVER_URL`, `A2A_BASE_URL`.
- `README.md` updated with architecture overview and new startup instructions.

**Todo List:**
1. Update `backend/config.py` — add `mcp_server_url: str = "http://127.0.0.1:8001"`, `a2a_base_url: str = "http://127.0.0.1:8000"`, `crewai_verbose: bool = False`.
2. Update `backend/api/main.py` — import and mount A2A router at `/agents`; mount MCP sub-app at `/mcp`.
3. Update `requirements.txt` — add `crewai>=0.80.0`, `crewai-tools>=0.14.0`, `mcp>=1.9.0`, verify `httpx>=0.28.0` is present.
4. Update `run.py` — add `mcp-server` CLI command: `uvicorn backend.mcp_server.app:app --host 127.0.0.1 --port 8001`.
5. Update `.env.example` — add `MCP_SERVER_URL=http://127.0.0.1:8001` and `A2A_BASE_URL=http://127.0.0.1:8000`.
6. Update `README.md` — add new architecture section with the five frameworks, update startup steps to include `python run.py mcp-server`.

**Relevant Context:**
- `backend/api/main.py` — existing router mounts, lifespan, CORS config.
- `backend/config.py` — `Settings(BaseSettings)` class.
- `run.py` — CLI command registration pattern.
- `.env.example` — existing environment variable documentation.
- Security rule: all server bindings must use `127.0.0.1`.

---

### Sub-Task 6 — Integration Tests and Smoke Test Update

**Status:** `[x] done`

**Intent:**
Ensure the full integrated system is covered by tests. Update `smoke_test.py` to exercise the MCP and A2A endpoints, and add integration tests that validate the full chain: LangGraph → CrewAI crew → MCP tool call → A2A delegation.

**Expected Outcomes:**
- `smoke_test.py` updated to:
  - Verify `GET /agents` returns three AgentCards.
  - Verify `GET /mcp/tools/list` returns five tools.
  - Verify the existing L1→L2→L3→Handoff flow still works end-to-end.
- `tests/test_integration.py` added with tests for:
  - MCPClient calling each tool against the running MCP server.
  - A2AClient sending a task to each agent endpoint and receiving a `TaskResponse`.
  - LangGraph diagnostics node emitting tool calls and routing to ToolNode.

**Todo List:**
1. Update `smoke_test.py` — add assertions for `/agents` (expect 3 cards) and `/mcp/tools/list` (expect 5 tools).
2. Create `tests/test_integration.py` — write integration tests using `pytest-asyncio` and `httpx.AsyncClient` pointed at the test FastAPI app (using `TestClient` or `AsyncClient` from `httpx`).
3. Verify all existing tests in `tests/` still pass after the changes from Sub-Tasks 1–5.
4. Fix any import or compatibility issues found during test runs.

**Relevant Context:**
- `smoke_test.py` — existing end-to-end test pattern.
- `tests/` — existing pytest suite.
- FastAPI `TestClient` / `httpx.AsyncClient` for testing async routes.

---

## Dependency Map

```
Sub-Task 1 (MCP Server)
    │
    ├──► Sub-Task 3 (CrewAI) uses MCPClient from Sub-Task 1
    │
Sub-Task 2 (A2A)
    │
    ├──► Sub-Task 3 (CrewAI) exposes A2A task endpoints
    │
Sub-Task 3 (CrewAI) depends on Sub-Tasks 1 & 2
    │
Sub-Task 4 (LangGraph Tools) is independent; can run in parallel with Sub-Tasks 1-3
    │
Sub-Task 5 (Wiring) depends on Sub-Tasks 1, 2, 3, 4
    │
Sub-Task 6 (Tests) depends on all previous sub-tasks
```

---

## New Files to Create

| File | Purpose |
|------|---------|
| `backend/mcp_server/__init__.py` | Package init |
| `backend/mcp_server/tools.py` | Five MCP tool handlers |
| `backend/mcp_server/app.py` | Standalone FastAPI MCP app |
| `backend/mcp_server/client.py` | MCPClient for LangGraph nodes |
| `backend/a2a/__init__.py` | Package init |
| `backend/a2a/schemas.py` | AgentCard, TaskRequest, TaskResponse Pydantic models |
| `backend/a2a/agent_cards.py` | L1/L2/L3 AgentCard definitions |
| `backend/a2a/client.py` | A2AClient for agent delegation |
| `backend/a2a/router.py` | FastAPI router for /agents endpoints |
| `backend/crews/__init__.py` | Package init |
| `backend/crews/l1_crew.py` | CrewAI L1 agent + crew |
| `backend/crews/l2_crew.py` | CrewAI L2 agent + crew |
| `backend/crews/l3_crew.py` | CrewAI L3 agent + crew |
| `backend/graph/tools.py` | @tool functions + ToolNode |
| `tests/test_mcp_server.py` | MCP server unit tests |
| `tests/test_a2a.py` | A2A schema and client tests |
| `tests/test_crews.py` | CrewAI crew runner tests |
| `tests/test_tools.py` | LangGraph tool function tests |
| `tests/test_integration.py` | End-to-end integration tests |

## Files to Modify

| File | Change |
|------|--------|
| `backend/api/main.py` | Mount `/mcp` and `/agents` routers |
| `backend/config.py` | Add MCP/A2A/CrewAI config fields |
| `backend/graph/nodes.py` | Replace LLM calls with CrewAI runners in L1/L2/L3 nodes; bind tools in diagnostics node |
| `backend/graph/workflow.py` | Add ToolNode, conditional tool-use edge |
| `backend/graph/routing.py` | Add `should_use_tools` routing function |
| `requirements.txt` | Add crewai, crewai-tools, mcp, httpx |
| `run.py` | Add `mcp-server` command |
| `.env.example` | Document new env vars |
| `smoke_test.py` | Add MCP/A2A assertions |
| `README.md` | Document new architecture |
