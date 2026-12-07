"""
Frameworks Monitor page — Admin only.

Displays the live status of every AI framework integrated in this system:
  FastAPI · LangGraph · MCP · A2A · CrewAI · Tools / Agents
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils


# ── Helpers ───────────────────────────────────────────────────

def _badge(ok: bool) -> str:
    return "🟢 Online" if ok else "🔴 Offline"


def _section(title: str, icon: str) -> None:
    st.markdown(f"### {icon} {title}")


def _kv(label: str, value: str) -> None:
    st.markdown(f"**{label}:** `{value}`")


# ── Page ──────────────────────────────────────────────────────

def render() -> None:
    token = auth_utils.get_token()
    if not token:
        st.warning("Authentication required.")
        return

    st.title("🧩 Frameworks Monitor")
    st.caption(
        "Live status of every AI framework integrated in this application: "
        "FastAPI · LangGraph · MCP · A2A · CrewAI · Tools & Agents"
    )
    st.markdown("---")

    col_refresh, _ = st.columns([1, 4])
    with col_refresh:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    # ── 1. FastAPI ────────────────────────────────────────────
    st.markdown("---")
    _section("FastAPI — REST API Layer", "⚡")
    st.markdown(
        "FastAPI serves as the primary HTTP gateway. It exposes all REST endpoints, "
        "mounts the MCP tool router at `/mcp`, registers A2A agent discovery at `/agents`, "
        "and handles JWT authentication + CORS."
    )

    health = api.system_health(token)
    backend_ok = health.get("backend") == "online"
    db_ok = health.get("database") == "online"
    chroma_ok = health.get("chromadb") == "online"

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Backend API", _badge(backend_ok))
    with col2:
        st.metric("SQLite Database", _badge(db_ok))
    with col3:
        st.metric("ChromaDB (RAG)", _badge(chroma_ok))

    with st.expander("FastAPI details"):
        _kv("Base URL", "http://127.0.0.1:8000")
        _kv("Docs", "http://127.0.0.1:8000/docs")
        _kv("LLM Model", health.get("llm_model", "—"))
        _kv("Embedding Model", health.get("embedding_model", "—"))
        _kv("Documents in VectorDB", str(health.get("document_count", "—")))
        _kv("Mounted routers", "/auth · /incidents · /admin · /mcp · /agents")

    # ── 2. MCP (Model Context Protocol) ──────────────────────
    st.markdown("---")
    _section("MCP — Model Context Protocol", "🔌")
    st.markdown(
        "MCP is the **single source of truth** for all operational tool calls. "
        "LangGraph nodes never call RAG or the database directly — every tool call "
        "goes through `MCPClient → POST /mcp/tools/call → MCP handler → RAG / SQLite`. "
        "The MCP server is also available standalone on port 8001."
    )

    mcp_data = api.mcp_list_tools(token)
    mcp_ok = "error" not in mcp_data and mcp_data.get("count", 0) == 5
    tools = mcp_data.get("tools", [])

    col1, col2 = st.columns(2)
    with col1:
        st.metric("MCP Router (/mcp)", _badge(mcp_ok))
    with col2:
        st.metric("Registered Tools", str(mcp_data.get("count", "—")))

    if tools:
        with st.expander("Registered MCP tools"):
            for t in tools:
                name = t.get("name", "unknown")
                desc = t.get("description", "")
                schema = t.get("inputSchema", {})
                required = schema.get("required", [])
                st.markdown(f"**`{name}`**")
                st.caption(f"{desc[:120]}{'...' if len(desc) > 120 else ''}")
                if required:
                    st.caption(f"Required args: `{', '.join(required)}`")
                st.markdown("---")
    elif "error" in mcp_data:
        st.warning(f"MCP endpoint returned an error: {mcp_data['error']}")

    with st.expander("MCP architecture"):
        st.code(
            "LangGraph node\n"
            "  → _call_mcp_tool(tool_name, args)\n"
            "    → MCPClient.call_tool_sync()\n"
            "      → POST /mcp/tools/call\n"
            "        → MCP tool handler (backend/mcp_server/tools.py)\n"
            "          → RAG retriever / SQLite repository",
            language="text",
        )

    # ── 3. A2A (Agent-to-Agent) ───────────────────────────────
    st.markdown("---")
    _section("A2A — Agent-to-Agent Protocol", "🤝")
    st.markdown(
        "A2A (Google's Agent-to-Agent protocol) gives each resolution tier a formal "
        "`AgentCard` descriptor. Agents discover each other via `GET /agents` and "
        "delegate tasks via `POST /agents/{id}/tasks` using structured `TaskRequest` / "
        "`TaskResponse` schemas."
    )

    a2a_data = api.a2a_list_agents(token)
    a2a_ok = "error" not in a2a_data and a2a_data.get("count", 0) == 3
    agents = a2a_data.get("agents", [])

    col1, col2 = st.columns(2)
    with col1:
        st.metric("A2A Router (/agents)", _badge(a2a_ok))
    with col2:
        st.metric("Registered Agents", str(a2a_data.get("count", "—")))

    if agents:
        with st.expander("Registered A2A AgentCards"):
            for agent in agents:
                aid = agent.get("id", "?")
                name = agent.get("name", "?")
                desc = agent.get("description", "")
                url = agent.get("url", "")
                skills = agent.get("skills", [])
                version = agent.get("version", "1.0.0")
                st.markdown(f"**`{aid}`** — {name} `v{version}`")
                st.caption(f"{desc[:120]}{'...' if len(desc) > 120 else ''}")
                if url:
                    st.caption(f"Endpoint: `{url}`")
                if skills:
                    skill_names = [s.get("name", "?") for s in skills]
                    st.caption(f"Skills: {', '.join(skill_names)}")
                st.markdown("---")
    elif "error" in a2a_data:
        st.warning(f"A2A endpoint returned an error: {a2a_data['error']}")

    with st.expander("A2A task flow"):
        st.code(
            "Caller\n"
            "  → A2AClient.send_task(agent_card, TaskRequest)\n"
            "    → POST /agents/{agent_id}/tasks\n"
            "      → A2A router → _dispatch_to_crew(agent_id, task)\n"
            "        → run_l1/l2/l3_crew(context) → CrewAI → LLM\n"
            "          → TaskResponse returned to caller",
            language="text",
        )

    # ── 4. CrewAI ─────────────────────────────────────────────
    st.markdown("---")
    _section("CrewAI — Multi-Agent Reasoning", "🤖")
    st.markdown(
        "CrewAI powers the **reasoning layer** for L1, L2, and L3 resolution. "
        "Each tier has a dedicated single-agent `Crew` with a domain-specialist `Agent` "
        "(role, goal, backstory) and a `Task` (description, expected output). "
        "LangGraph remains the workflow orchestrator; CrewAI handles the LLM reasoning step "
        "inside each resolution node."
    )

    crews = [
        ("L1 Crew", "l1_agent", "IT Support Specialist — first-response troubleshooting", "backend/crews/l1_crew.py"),
        ("L2 Crew", "l2_agent", "IT Systems Engineer — specialist root-cause analysis", "backend/crews/l2_crew.py"),
        ("L3 Crew", "l3_agent", "IT Expert / SRE — deep expert investigation", "backend/crews/l3_crew.py"),
    ]

    with st.expander("Crew definitions"):
        for crew_name, aid, role, source in crews:
            col1, col2 = st.columns([1, 3])
            with col1:
                st.markdown(f"**{crew_name}**")
                st.caption(f"`{aid}`")
            with col2:
                st.markdown(f"*{role}*")
                st.caption(f"Source: `{source}`")

    st.markdown(
        "**Call chain:** `LangGraph node → run_l1/l2/l3_crew(context) → CrewAI.kickoff() → LLM → parsed result dict`"
    )

    # ── 5. LangGraph ─────────────────────────────────────────
    st.markdown("---")
    _section("LangGraph — Workflow Orchestration", "🔀")
    st.markdown(
        "LangGraph is the **top-level workflow orchestrator**. It manages the full incident "
        "lifecycle as a stateful directed graph: RAG retrieval → L1 resolution → diagnostics → "
        "routing → L2/L3 → human handoff. LangGraph handles state persistence, "
        "human-in-the-loop pause/resume, checkpointing, and conditional routing."
    )

    workflow_nodes = [
        ("rag", "RAG retrieval via MCP search_knowledge_base"),
        ("l1_resolution", "CrewAI L1 Crew — first-response steps"),
        ("l1_verification", "Human pause — did L1 resolve it?"),
        ("diagnostics", "LLM-generated diagnostic question (MCP for RAG refresh)"),
        ("routing_decision", "LLM routes: L2 / MORE_DIAGNOSTICS / HUMAN_HANDOFF"),
        ("l2_resolution", "CrewAI L2 Crew — specialist analysis"),
        ("l2_verification", "Human pause — did L2 resolve it?"),
        ("l3_resolution", "CrewAI L3 Crew — expert analysis"),
        ("l3_verification", "Human pause — did L3 resolve it?"),
        ("human_handoff", "Escalate to human support agent"),
        ("generate_final_response", "Mark RESOLVED, write final message"),
        ("persist_incident", "Write full state to SQLite"),
    ]

    with st.expander("Workflow nodes"):
        for node, description in workflow_nodes:
            st.markdown(f"**`{node}`** — {description}")

    st.markdown(
        "**State:** `IncidentState` TypedDict with 29 fields flows through every node. "
        "Checkpointed in-memory by `MemorySaver`; restored on resume via `thread_id`."
    )

    # ── 6. Tools & Agents summary ─────────────────────────────
    st.markdown("---")
    _section("Tools & Agents — Integration Summary", "🛠️")
    st.markdown(
        "All tools are **MCP tools** — not LangChain `@tool` decorators or LangGraph `ToolNode`. "
        "The `backend/graph/tools.py` module is now an **MCP registry reference** listing the 5 "
        "canonical tool names. LangGraph nodes call tools via `MCPClient.call_tool_sync()` — "
        "a single call site with structured logging and graceful error fallback."
    )

    registry_tools = [
        ("search_knowledge_base", "Semantic ChromaDB search — feeds RAG context to CrewAI"),
        ("create_incident", "Creates a new incident record in SQLite"),
        ("get_incident_status", "Fetches incident status + metadata from SQLite"),
        ("escalate_incident", "Marks incident ESCALATED, records escalation reason"),
        ("list_handoffs", "Returns pending human-handoff queue"),
    ]

    with st.expander("MCP tool registry (backend/graph/tools.py)"):
        for tool_name, description in registry_tools:
            st.markdown(f"**`{tool_name}`** — {description}")

    # ── Full architecture diagram ─────────────────────────────
    st.markdown("---")
    _section("Full Architecture Flow", "📐")
    st.code(
        "Streamlit (port 8501)\n"
        "  │\n"
        "  ▼\n"
        "FastAPI (port 8000)  ← /auth  /incidents  /admin  /mcp  /agents\n"
        "  │\n"
        "  ▼\n"
        "IncidentService\n"
        "  │\n"
        "  ▼\n"
        "LangGraph Workflow (orchestrator — stateful, checkpointed)\n"
        "  │\n"
        "  ├── RAG Node ──────────────────────► MCPClient\n"
        "  │                                      └─► POST /mcp/tools/call\n"
        "  │                                            └─► search_knowledge_base → ChromaDB\n"
        "  │\n"
        "  ├── L1 Node ──► CrewAI L1 Crew  ◄── A2A AgentCard (l1_agent)\n"
        "  ├── L2 Node ──► CrewAI L2 Crew  ◄── A2A AgentCard (l2_agent)\n"
        "  ├── L3 Node ──► CrewAI L3 Crew  ◄── A2A AgentCard (l3_agent)\n"
        "  │\n"
        "  ├── Diagnostics Node ─────────────► MCPClient (RAG refresh on round 1)\n"
        "  │\n"
        "  ├── Routing Decision ─────────────► L2 | MORE_DIAGNOSTICS | HUMAN_HANDOFF\n"
        "  │\n"
        "  ├── Human Handoff ────────────────► SQLite HumanHandoff record\n"
        "  │\n"
        "  └── Persist Incident ─────────────► SQLite Incident record (full state)\n"
        "\n"
        "MCP Server (also on port 8001 standalone)\n"
        "  ├── search_knowledge_base  → RAG retriever → ChromaDB\n"
        "  ├── create_incident        → SQLite\n"
        "  ├── get_incident_status    → SQLite\n"
        "  ├── escalate_incident      → SQLite\n"
        "  └── list_handoffs          → SQLite\n"
        "\n"
        "A2A Agent endpoints\n"
        "  ├── GET  /agents               → list AgentCards\n"
        "  ├── GET  /agents/{id}          → single AgentCard\n"
        "  └── POST /agents/{id}/tasks    → delegate task → CrewAI crew",
        language="text",
    )

    st.markdown("---")
    st.caption("⚠️ API keys and secrets are never displayed here for security reasons.")
