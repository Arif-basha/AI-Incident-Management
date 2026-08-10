"""
New Incident page: ChatGPT-style interface for troubleshooting.
"""
import streamlit as st
from typing import Optional
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.chat import render_conversation, render_verification_buttons, render_diagnostic_input


def render() -> None:
    token = auth_utils.get_token()
    user = auth_utils.get_user()
    if not token or not user:
        return

    st.title("🆕 New Incident")
    st.caption("Describe your technical issue and the AI will guide you through troubleshooting.")

    # ── If no active workflow, show the input form ──
    workflow_state = st.session_state.get("workflow_state")
    if not workflow_state:
        _show_incident_form(token)
        return

    # ── Active workflow ──
    _show_active_workflow(token, workflow_state)


def _show_incident_form(token: str) -> None:
    st.markdown("---")
    query = st.text_area(
        "Describe your issue:",
        placeholder="e.g. My VPN is not connecting, I get a timeout error...",
        height=100,
        key="new_incident_query",
    )
    if st.button("🚀 Start Troubleshooting", type="primary", disabled=not query.strip()):
        if query.strip():
            with st.spinner("🔍 AI is analyzing your issue..."):
                try:
                    state = api.create_incident(token, query.strip())
                    st.session_state["workflow_state"] = state
                    st.session_state["workflow_thread_id"] = state.get("thread_id")
                    st.session_state["workflow_incident_id"] = state.get("incident_id")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to start incident: {exc}")


def _show_active_workflow(token: str, state: dict) -> None:
    """Display the active workflow conversation and handle user interactions."""
    incident_id = st.session_state.get("workflow_incident_id", "")
    thread_id = st.session_state.get("workflow_thread_id", "")
    status = state.get("status", "IN_PROGRESS")

    # Status header
    if status == "RESOLVED":
        st.success(f"✅ Incident RESOLVED — ID: `{incident_id}`")
    elif status == "ESCALATED":
        st.error(f"🚨 Incident ESCALATED to Human Support — ID: `{incident_id}`")
    else:
        st.info(f"🔄 Incident in progress — ID: `{incident_id}`")

    st.markdown("---")

    # Display conversation history
    history = state.get("conversation_history", [])
    render_conversation(history)

    # Handle user input if workflow is awaiting
    awaiting = state.get("awaiting_user_input", False)
    input_type = state.get("user_input_type", "none")
    current_node = state.get("current_node", "")

    if awaiting and status == "IN_PROGRESS":
        st.markdown("---")
        if input_type == "verification":
            answer = render_verification_buttons(key_prefix=f"verif_{current_node}")
            if answer:
                _submit_verification(token, thread_id, answer)

        elif input_type == "diagnostic":
            questions = state.get("diagnostic_questions", [])
            unanswered = [q for q in questions if q.get("answer") is None]
            question_text = unanswered[-1]["question"] if unanswered else "Please provide more information."
            answer = render_diagnostic_input(question_text, key=f"diag_{len(questions)}")
            if answer:
                _submit_diagnostic(token, thread_id, answer)

    elif status in ("RESOLVED", "ESCALATED"):
        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📋 View Incident Details"):
                session_utils.set_active_incident(incident_id)
                session_utils.navigate("incident_details")
        with col2:
            if st.button("➕ Start New Incident", type="primary"):
                _clear_workflow()
                st.rerun()


def _submit_verification(token: str, thread_id: str, answer: str) -> None:
    """Submit YES/NO to the backend and update workflow state."""
    input_type = "verification_yes" if answer == "yes" else "verification_no"
    with st.spinner("AI is processing your response..."):
        try:
            new_state = api.resume_incident(
                token=token,
                thread_id=thread_id,
                user_input=answer,
                input_type=input_type,
            )
            st.session_state["workflow_state"] = new_state
            st.rerun()
        except Exception as exc:
            st.error(f"Error: {exc}")


def _submit_diagnostic(token: str, thread_id: str, answer: str) -> None:
    """Submit a diagnostic answer to the backend."""
    with st.spinner("AI is analyzing your answer..."):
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
    """Clear all workflow session state."""
    for key in ["workflow_state", "workflow_thread_id", "workflow_incident_id"]:
        st.session_state.pop(key, None)
