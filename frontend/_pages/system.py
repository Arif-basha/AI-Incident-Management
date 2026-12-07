"""
Admin System Health page.
Shows backend components, MCP tools, and A2A agents.
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils
from frontend.components.metric_card import metric_card


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    st.title("⚙️ System Health")
    st.caption("Real-time status of all system components and integrated frameworks.")
    st.markdown("---")

    if st.button("🔄 Refresh Status"):
        st.rerun()

    # ── Core backend health ───────────────────────────────────
    health = api.system_health(token)
    if not health or health.get("backend") == "timeout":
        st.error("System health check timed out. The backend may still be initialising (e.g. building the vector store). Please wait a moment and click Refresh Status.")
        return
    if health.get("backend") == "error":
        st.error("Could not load system health. Check that the backend is running.")
        return

    def _status_icon(s: str) -> str:
        if "online" in s.lower() or "configured" in s.lower():
            return "🟢"
        if "error" in s.lower() or "offline" in s.lower():
            return "🔴"
        return "🟡"

    st.subheader("Core Components")
    components = [
        ("Backend API", "backend"),
        ("Database", "database"),
        ("ChromaDB", "chromadb"),
        ("LLM", "llm"),
        ("RAG Pipeline", "rag"),
    ]
    for label, key in components:
        status = health.get(key, "unknown")
        icon = _status_icon(status)
        color = "#22c55e" if "🟢" in icon else "#ef4444" if "🔴" in icon else "#f59e0b"
        metric_card(f"{icon} {label}", status, color=color)

    st.markdown("---")
    st.subheader("Configuration")
    config_items = {
        "LLM Model": health.get("llm_model", "—"),
        "Embedding Model": health.get("embedding_model", "—"),
        "ChromaDB Path": health.get("chroma_path", "—"),
        "Documents in Vector DB": str(health.get("document_count", "—")),
    }
    for k, v in config_items.items():
        st.markdown(f"**{k}:** `{v}`")

    # ── MCP tools status ──────────────────────────────────────
    st.markdown("---")
    st.subheader("🔌 MCP Tools (Model Context Protocol)")

    mcp_data = api.mcp_list_tools(token)
    mcp_ok = "error" not in mcp_data and mcp_data.get("count", 0) == 5
    mcp_color = "#22c55e" if mcp_ok else "#ef4444"
    mcp_status = f"{'OK — ' if mcp_ok else 'ERROR — '}{mcp_data.get('count', 0)} tools registered"
    metric_card("🟢 MCP Router" if mcp_ok else "🔴 MCP Router", mcp_status, color=mcp_color)

    tools = mcp_data.get("tools", [])
    if tools:
        with st.expander(f"MCP tool list ({len(tools)} tools)", expanded=False):
            for t in tools:
                name = t.get("name", "?")
                desc = t.get("description", "")
                st.markdown(f"**`{name}`** — {desc[:80]}{'...' if len(desc) > 80 else ''}")
    elif "error" in mcp_data:
        st.warning(f"MCP error: {mcp_data['error']}")

    # ── A2A agents status ─────────────────────────────────────
    st.markdown("---")
    st.subheader("🤝 A2A Agents (Agent-to-Agent Protocol)")

    a2a_data = api.a2a_list_agents(token)
    a2a_ok = "error" not in a2a_data and a2a_data.get("count", 0) == 3
    a2a_color = "#22c55e" if a2a_ok else "#ef4444"
    a2a_status = f"{'OK — ' if a2a_ok else 'ERROR — '}{a2a_data.get('count', 0)} agents registered"
    metric_card("🟢 A2A Router" if a2a_ok else "🔴 A2A Router", a2a_status, color=a2a_color)

    agents = a2a_data.get("agents", [])
    if agents:
        with st.expander(f"A2A agent cards ({len(agents)} agents)", expanded=False):
            for agent in agents:
                aid = agent.get("id", "?")
                name = agent.get("name", "?")
                url = agent.get("url", "")
                desc = agent.get("description", "")
                st.markdown(f"**`{aid}`** — {name}")
                st.caption(f"{desc[:80]}{'...' if len(desc) > 80 else ''}")
                if url:
                    st.caption(f"Endpoint: `{url}`")
    elif "error" in a2a_data:
        st.warning(f"A2A error: {a2a_data['error']}")

    st.markdown("---")
    st.caption("⚠️ API keys and secrets are never displayed here for security reasons.")
    st.caption("💡 For full framework details, visit the **🧩 Frameworks** page.")
