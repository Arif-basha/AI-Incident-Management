"""
New Incident page: ChatGPT-style troubleshooting interface.
Workflow: L1 → (NO) → Diagnostic Q&A → L2 → (NO) → L3 → (NO) → Human Handoff
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.chat import render_conversation


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    st.title("🆕 New Incident")
    st.caption("Describe your technical issue and the AI will guide you through troubleshooting.")

    workflow_state = st.session_state.get("workflow_state")

    # ── No active incident → show input form ──
    if not workflow_state:
        _show_incident_form(token)
        return

    # ── Active incident ──
    _show_active_workflow(token, workflow_state)


def _show_incident_form(token: str) -> None:
    st.markdown("---")
    query = st.text_area(
        "Describe your issue:",
        placeholder="e.g. My VPN is not connecting and I get a timeout error...",
        height=110,
        key="new_incident_query",
    )
    if st.button("🚀 Start Troubleshooting", type="primary", disabled=not query.strip()):
        with st.spinner("🔍 Analysing your issue and retrieving knowledge base..."):
            try:
                state = api.create_incident(token, query.strip())
                st.session_state["workflow_state"] = state
                st.session_state["workflow_thread_id"] = state.get("thread_id")
                st.session_state["workflow_incident_id"] = state.get("incident_id")
                st.rerun()
            except Exception as exc:
                st.error(f"Failed to start incident: {exc}")


def _show_active_workflow(token: str, state: dict) -> None:
    incident_id = st.session_state.get("workflow_incident_id", "")
    thread_id = st.session_state.get("workflow_thread_id", "")
    status = state.get("status", "IN_PROGRESS")
    current_node = state.get("current_node", "")

    # ── Status banner ──
    if status == "RESOLVED":
        st.success(f"✅ **RESOLVED** — Incident ID: `{incident_id}`")
    elif status == "ESCALATED":
        st.error(f"🚨 **ESCALATED to Human Support** — Incident ID: `{incident_id}`")
    else:
        node_labels = {
            "l1_resolution": "🔵 L1 First Response",
            "diagnostics": "🔎 Collecting Diagnostics",
            "routing_decision": "⚙️ Analysing Diagnostics",
            "l2_resolution": "🟠 L2 Specialist Support",
            "l3_resolution": "🔴 L3 Expert Support",
        }
        label = node_labels.get(current_node, "🔄 In Progress")
        st.info(f"{label} — Incident ID: `{incident_id}`")

    st.markdown("---")

    # ── Conversation history ──
    history = state.get("conversation_history", [])
    render_conversation(history)

    # ── User interaction area ──
    awaiting = state.get("awaiting_user_input", False)
    input_type = state.get("user_input_type", "none")

    if awaiting and status == "IN_PROGRESS":
        st.markdown("---")

        if input_type == "verification":
            # Show YES / NO buttons — clear and unmissable
            st.markdown("### Did this resolve your issue?")
            col1, col2, col3 = st.columns([1, 1, 3])
            with col1:
                if st.button("✅  Yes, Resolved", key=f"yes_{current_node}", type="primary", use_container_width=True):
                    _submit_verification(token, thread_id, resolved=True)
            with col2:
                if st.button("❌  No, Still Broken", key=f"no_{current_node}", use_container_width=True):
                    _submit_verification(token, thread_id, resolved=False)

        elif input_type == "diagnostic":
            # Find the unanswered question text
            questions = state.get("diagnostic_questions", [])
            unanswered = [q for q in questions if q.get("answer") is None]
            question_text = unanswered[-1]["question"] if unanswered else "Please provide more details:"

            st.markdown(f"### 💬 {question_text}")
            answer_key = f"diag_answer_{len(questions)}"
            answer = st.text_area(
                "Your answer:",
                key=answer_key,
                placeholder="Type your answer here...",
                height=80,
            )
            if st.button("Submit Answer →", key=f"diag_submit_{len(questions)}", type="primary"):
                if answer.strip():
                    _submit_diagnostic(token, thread_id, answer.strip())
                else:
                    st.warning("Please type an answer before submitting.")

    elif status in ("RESOLVED", "ESCALATED"):
        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📋 View Full Incident Details", use_container_width=True):
                session_utils.set_active_incident(incident_id)
                session_utils.navigate("incident_details")
        with col2:
            if st.button("➕ Start New Incident", type="primary", use_container_width=True):
                _clear_workflow()
                st.rerun()


def _submit_verification(token: str, thread_id: str, resolved: bool) -> None:
    input_type = "verification_yes" if resolved else "verification_no"
    label = "Yes, resolved." if resolved else "No, not resolved."
    with st.spinner("Processing your response..."):
        try:
            new_state = api.resume_incident(
                token=token,
                thread_id=thread_id,
                user_input=label,
                input_type=input_type,
            )
            st.session_state["workflow_state"] = new_state
            st.rerun()
        except Exception as exc:
            st.error(f"Error: {exc}")


def _submit_diagnostic(token: str, thread_id: str, answer: str) -> None:
    with st.spinner("Analysing your answer..."):
        try:
            new_state = api.resume_incident(
                token=token,
                thread_id=thread_id,
                user_input=answer,
                input_type="diagnostic",
            )
            st.session_state["workflow_state"] = new_state
            st.rerun()
        except Exception as exc:
            st.error(f"Error: {exc}")


def _clear_workflow() -> None:
    for key in ["workflow_state", "workflow_thread_id", "workflow_incident_id"]:
        st.session_state.pop(key, None)
