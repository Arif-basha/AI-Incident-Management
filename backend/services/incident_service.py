"""
Incident service: orchestrates the LangGraph workflow with DB persistence.
"""
import logging
import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.database import models, repository
from backend.services.memory_service import (
    build_initial_state,
    restore_state_from_db,
    apply_user_verification,
    apply_diagnostic_answer,
)

logger = logging.getLogger(__name__)


def _get_workflow():
    from backend.graph.workflow import get_workflow
    return get_workflow()


def create_new_incident(
    db: Session,
    user_id: int,
    query: str,
) -> Dict[str, Any]:
    """
    Create a new incident record and run the workflow through RAG + L1.
    Returns the state after L1 resolution (paused, awaiting user input).
    """
    incident_id = str(uuid.uuid4())
    thread_id = str(uuid.uuid4())

    # Persist skeleton to DB first
    incident = models.Incident(
        incident_id=incident_id,
        thread_id=thread_id,
        user_id=user_id,
        user_query=query,
        status="IN_PROGRESS",
        conversation_history=[{"role": "user", "content": query}],
    )
    repository.create_incident(db, incident)

    # Build initial state
    initial_state = build_initial_state(query, user_id, incident_id, thread_id)
    config = {"configurable": {"thread_id": thread_id}}

    workflow = _get_workflow()
    # Run until first interrupt (after l1_resolution sets awaiting_user_input=True)
    final_state = None
    try:
        for event in workflow.stream(initial_state, config=config):
            node_name = list(event.keys())[0] if event else None
            if node_name:
                final_state = event[node_name]
                logger.debug("Workflow node completed: %s", node_name)
    except Exception as exc:
        logger.error("Workflow stream error: %s", exc)

    # Get the full current state from checkpointer
    try:
        current_state = workflow.get_state(config)
        state_values = current_state.values if current_state else initial_state
    except Exception:
        state_values = final_state or initial_state

    # Persist updated state to DB
    _persist_state_to_db(db, incident_id, state_values)

    return state_values


def resume_incident(
    db: Session,
    thread_id: str,
    user_id: int,
    user_input: str,
    input_type: str,  # "verification_yes" | "verification_no" | "diagnostic"
) -> Dict[str, Any]:
    """
    Resume an in-progress incident with user input.
    """
    incident = repository.get_incident_by_thread(db, thread_id)
    if not incident:
        raise ValueError(f"Incident with thread_id {thread_id} not found")
    if incident.user_id != user_id:
        raise PermissionError("Access denied to this incident")
    if incident.status != "IN_PROGRESS":
        return restore_state_from_db(incident)

    # Restore state from DB
    state = restore_state_from_db(incident)
    config = {"configurable": {"thread_id": thread_id}}
    workflow = _get_workflow()

    # Apply user input to state
    if input_type in ("verification_yes", "verification_no"):
        resolved = input_type == "verification_yes"
        state = apply_user_verification(state, resolved)
    elif input_type == "diagnostic":
        state = apply_diagnostic_answer(state, user_input)

    # Re-inject state into checkpointer by updating it
    try:
        workflow.update_state(config, state)
    except Exception as exc:
        logger.warning("Could not update checkpointer state: %s. Re-running from restored state.", exc)

    # Stream next steps
    try:
        for event in workflow.stream(state, config=config):
            node_name = list(event.keys())[0] if event else None
            if node_name:
                node_state = event[node_name]
                # Merge into state
                state = {**state, **node_state}
                logger.debug("Resume: node completed: %s", node_name)
                # Stop when awaiting user input again or workflow ends
                if state.get("awaiting_user_input"):
                    break
                if state.get("status") in ("RESOLVED", "ESCALATED"):
                    break
    except Exception as exc:
        logger.error("Workflow resume error: %s", exc)

    # Persist updated state
    _persist_state_to_db(db, incident.incident_id, state)
    return state


def _persist_state_to_db(db: Session, incident_id: str, state: Dict[str, Any]) -> None:
    """Save workflow state back to the database."""
    try:
        update_kwargs = {
            "retrieved_documents": state.get("retrieved_documents", []),
            "l1_resolution": state.get("l1_resolution", {}),
            "diagnostic_questions": state.get("diagnostic_questions", []),
            "diagnostic_answers": state.get("diagnostic_answers", []),
            "routing_decision": state.get("routing_decision", ""),
            "routing_confidence": state.get("routing_confidence", 0.0),
            "routing_reason": state.get("routing_reason", ""),
            "missing_information": state.get("missing_information", []),
            "l2_analysis": state.get("l2_analysis", {}),
            "l2_resolved": state.get("l2_resolved"),
            "l3_analysis": state.get("l3_analysis", {}),
            "l3_resolved": state.get("l3_resolved"),
            "human_handoff": state.get("human_handoff", False),
            "human_handoff_reason": state.get("human_handoff_reason", ""),
            "final_response": state.get("final_response", ""),
            "conversation_history": state.get("conversation_history", []),
            "status": state.get("status", "IN_PROGRESS"),
            "resolution_level": state.get("resolution_level", ""),
        }
        repository.update_incident(db, incident_id, **update_kwargs)

        # Create human handoff record if needed
        incident = repository.get_incident_by_id(db, incident_id)
        if incident and state.get("human_handoff") and not incident.handoff:
            from backend.database.models import HumanHandoff
            from backend.graph.nodes import (
                _format_l1_summary, _format_l2_summary,
                _format_l3_summary, _format_diagnostic_qa,
            )
            handoff = HumanHandoff(
                incident_id=incident.id,
                user_id=incident.user_id,
                issue_summary=state.get("query", ""),
                escalation_reason=state.get("human_handoff_reason", ""),
                ai_confidence=state.get("routing_confidence", 0.2),
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                diagnostics_summary=_format_diagnostic_qa(
                    state.get("diagnostic_questions", []),
                    state.get("diagnostic_answers", []),
                ),
                l2_summary=_format_l2_summary(state.get("l2_analysis", {})),
                l3_summary=_format_l3_summary(state.get("l3_analysis", {})),
            )
            repository.create_handoff(db, handoff)
    except Exception as exc:
        logger.error("Failed to persist state for incident %s: %s", incident_id, exc)
