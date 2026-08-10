"""
Incident details page: loads historical incident from DB (does NOT re-run workflow).
"""
import streamlit as st
from datetime import datetime
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.chat import render_conversation


def _fmt_date(dt_str) -> str:
    if not dt_str:
        return "—"
    try:
        dt = datetime.fromisoformat(str(dt_str).replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y %H:%M")
    except Exception:
        return str(dt_str)


def _status_badge(status: str) -> str:
    colors = {
        "RESOLVED": ("green", "✅"),
        "ESCALATED": ("red", "🚨"),
        "IN_PROGRESS": ("orange", "🔄"),
    }
    color, icon = colors.get(status, ("gray", "⚪"))
    return f":{color}[{icon} {status}]"


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    incident_id = session_utils.get_active_incident()
    if not incident_id:
        st.warning("No incident selected.")
        if st.button("← Back to My Incidents"):
            session_utils.navigate("incident_history")
        return

    # Load from backend (persistent DB)
    incident = api.get_incident_detail(token, incident_id)
    if not incident:
        st.error("Incident not found or access denied.")
        if st.button("← Back"):
            session_utils.navigate("incident_history")
        return

    # ── Header ──────────────────────────────────────────────
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title(f"🎫 Incident Details")
        st.caption(f"ID: `{incident.get('incident_id', '')}` | Thread: `{incident.get('thread_id', '')}`")
    with col2:
        status = incident.get("status", "IN_PROGRESS")
        st.markdown(f"**Status:** {_status_badge(status)}")
        if st.button("← Back"):
            session_utils.navigate("incident_history")

    st.markdown("---")

    # ── Metadata ────────────────────────────────────────────
    meta_col1, meta_col2, meta_col3 = st.columns(3)
    with meta_col1:
        st.metric("Created", _fmt_date(incident.get("created_at")))
    with meta_col2:
        st.metric("Updated", _fmt_date(incident.get("updated_at")))
    with meta_col3:
        level = incident.get("resolution_level", "") or "In Progress"
        st.metric("Resolution Level", level)

    st.markdown("---")

    # ── Original Query ──────────────────────────────────────
    with st.expander("🔍 Original Issue", expanded=True):
        st.markdown(f"**{incident.get('user_query', '')}**")

    # ── Conversation History ─────────────────────────────────
    with st.expander("💬 Conversation", expanded=True):
        history = incident.get("conversation_history") or []
        if history:
            render_conversation(history)
        else:
            st.caption("No conversation history.")

    # ── Retrieved Context ────────────────────────────────────
    retrieved = incident.get("retrieved_documents") or []
    if retrieved:
        with st.expander(f"📚 Retrieved Knowledge Base Context ({len(retrieved)} docs)"):
            for i, doc in enumerate(retrieved, 1):
                st.markdown(f"**Source {i}: {doc.get('source', 'Unknown')}**")
                st.text(doc.get("content", "")[:300] + "..." if len(doc.get("content", "")) > 300 else doc.get("content", ""))
                st.divider()

    # ── L1 Resolution ───────────────────────────────────────
    l1 = incident.get("l1_resolution") or {}
    if l1:
        with st.expander("🔵 L1 Resolution"):
            st.markdown(f"**Root Cause:** {l1.get('root_cause_hypothesis', '—')}")
            st.markdown(f"**Confidence:** {l1.get('confidence', 0):.0%}")
            steps = l1.get("resolution_steps", [])
            if steps:
                st.markdown("**Steps:**")
                for s in steps:
                    st.markdown(f"- {s}")

    # ── Diagnostics ──────────────────────────────────────────
    diag_q = incident.get("diagnostic_questions") or []
    diag_a = incident.get("diagnostic_answers") or []
    if diag_q:
        with st.expander(f"🔎 Diagnostics ({len(diag_q)} questions)"):
            answer_map = {a["question_id"]: a["answer"] for a in diag_a}
            for q in diag_q:
                qid = q.get("question_id", "")
                st.markdown(f"**Q:** {q.get('question', '')}")
                ans = answer_map.get(qid) or q.get("answer", "Not answered")
                st.markdown(f"**A:** {ans}")
                st.divider()

    # ── L2 Resolution ───────────────────────────────────────
    l2 = incident.get("l2_analysis") or {}
    if l2:
        with st.expander("🟠 L2 Resolution"):
            st.markdown(f"**Root Cause:** {l2.get('root_cause_analysis', '—')}")
            st.markdown(f"**Confidence:** {l2.get('confidence', 0):.0%}")
            steps = l2.get("resolution_steps", [])
            if steps:
                st.markdown("**Steps:**")
                for s in steps:
                    st.markdown(f"- {s}")
            if incident.get("l2_resolved") is not None:
                st.markdown(f"**L2 Resolved:** {'✅ Yes' if incident.get('l2_resolved') else '❌ No'}")

    # ── L3 Resolution ───────────────────────────────────────
    l3 = incident.get("l3_analysis") or {}
    if l3:
        with st.expander("🔴 L3 Expert Resolution"):
            st.markdown(f"**Root Cause:** {l3.get('root_cause', '—')}")
            st.markdown(f"**Confidence:** {l3.get('confidence', 0):.0%}")
            actions = l3.get("recommended_actions", [])
            if actions:
                st.markdown("**Recommended Actions:**")
                for a in actions:
                    st.markdown(f"- {a}")
            if incident.get("l3_resolved") is not None:
                st.markdown(f"**L3 Resolved:** {'✅ Yes' if incident.get('l3_resolved') else '❌ No'}")

    # ── Human Handoff ────────────────────────────────────────
    if incident.get("human_handoff"):
        with st.expander("🚨 Human Handoff"):
            st.error(f"**Escalation Reason:** {incident.get('human_handoff_reason', '—')}")

    # ── Final Response ───────────────────────────────────────
    final = incident.get("final_response", "")
    if final:
        with st.expander("✅ Final Response", expanded=True):
            st.markdown(final)

    # ── Resume option for IN_PROGRESS incidents ──────────────
    if status == "IN_PROGRESS":
        st.markdown("---")
        st.info("This incident is still in progress. You can continue troubleshooting from **New Incident**.")
        if st.button("▶️ Resume Troubleshooting", type="primary"):
            # Load workflow state
            st.session_state["workflow_state"] = {
                "incident_id": incident.get("incident_id"),
                "thread_id": incident.get("thread_id"),
                "status": "IN_PROGRESS",
                "awaiting_user_input": False,
                "user_input_type": "none",
                "current_node": "persisted",
                "conversation_history": incident.get("conversation_history", []),
            }
            st.session_state["workflow_incident_id"] = incident.get("incident_id")
            st.session_state["workflow_thread_id"] = incident.get("thread_id")
            session_utils.navigate("new_incident")
