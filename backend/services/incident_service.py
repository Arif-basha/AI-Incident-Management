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
    looks_resolved,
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
    accumulated_state = dict(initial_state)
    try:
        for event in workflow.stream(initial_state, config=config):
            node_name = list(event.keys())[0] if event else None
            if node_name:
                node_state = event[node_name]
                for k, v in node_state.items():
                    if k == "conversation_history":
                        existing = accumulated_state.get("conversation_history", [])
                        incoming = v if isinstance(v, list) else []
                        existing_contents = {
                            (m.get("role"), m.get("content")) for m in existing
                        }
                        new_msgs = [
                            m for m in incoming
                            if (m.get("role"), m.get("content")) not in existing_contents
                        ]
                        accumulated_state["conversation_history"] = existing + new_msgs
                    else:
                        accumulated_state[k] = v
                logger.debug("Workflow node completed: %s", node_name)
    except Exception as exc:
        logger.error("Workflow stream error: %s", exc)

    # Get the full current state from checkpointer (authoritative)
    try:
        current_state = workflow.get_state(config)
        if current_state and current_state.values:
            # Merge checkpointer state but preserve our accumulated conversation_history
            # if it's longer (checkpointer may have accumulated via operator.add)
            cs = dict(current_state.values)
            if len(cs.get("conversation_history", [])) >= len(
                accumulated_state.get("conversation_history", [])
            ):
                state_values = cs
            else:
                state_values = accumulated_state
        else:
            state_values = accumulated_state
    except Exception:
        state_values = accumulated_state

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

    Strategy:
    1. Restore authoritative state from DB (cross-restart safe).
    2. Apply user input (verification answer or diagnostic answer).
    3. Push the updated state back into the MemorySaver checkpointer via
       update_state().  This tells the graph "the user answered; continue
       from the next node".
    4. Call workflow.stream(None, config) — None means "use the checkpoint",
       NOT restart from the beginning.
    5. Accumulate conversation_history manually (operator.add semantics).
    6. Persist final state to DB.
    """
    incident = repository.get_incident_by_thread(db, thread_id)
    if not incident:
        raise ValueError(f"Incident with thread_id {thread_id} not found")
    if incident.user_id != user_id:
        raise PermissionError("Access denied to this incident")
    if incident.status != "IN_PROGRESS":
        return restore_state_from_db(incident)

    # Free-text "it's fixed" at any point counts as a YES
    if input_type == "diagnostic" and looks_resolved(user_input):
        input_type = "verification_yes"

    config = {"configurable": {"thread_id": thread_id}}
    workflow = _get_workflow()

    # ── Step 1: Get the current checkpointed state (if it exists) ────────────
    # If the backend restarted the MemorySaver is empty — we restore from DB.
    try:
        cp = workflow.get_state(config)
        if cp and cp.values:
            state = dict(cp.values)
            logger.debug("Restored state from MemorySaver checkpoint")
        else:
            state = restore_state_from_db(incident)
            logger.debug("Restored state from DB (MemorySaver empty)")
    except Exception:
        state = restore_state_from_db(incident)
        logger.debug("Restored state from DB (MemorySaver error)")

    # ── Step 2: Apply user input ──────────────────────────────────────────────
    prior_node = state.get("current_node", "l1_resolution")
    if input_type in ("verification_yes", "verification_no"):
        resolved = input_type == "verification_yes"
        state = apply_user_verification(state, resolved)
        if resolved:
            # Resolved at any point: close the incident now, no further AI response.
            from backend.graph.nodes import generate_final_response_node
            out = generate_final_response_node(state)
            for k, v in out.items():
                if k == "conversation_history":
                    state["conversation_history"] = state.get("conversation_history", []) + v
                else:
                    state[k] = v
            _persist_state_to_db(db, incident.incident_id, state)
            return state
    elif input_type == "diagnostic":
        state = apply_diagnostic_answer(state, user_input)

    # ── Step 3: Push updated state into checkpointer ─────────────────────────
    # update_state() with as_node=the-last-completed-node makes the graph
    # continue from the routing edge that was previously pending.
    last_node = prior_node
    # Map persisted/display node names back to real graph node names
    node_map = {
        "l1_resolution": "l1_resolution",
        "diagnostics": "diagnostics",
        "routing_decision": "routing_decision",
        "l2_resolution": "l2_resolution",
        "l3_resolution": "l3_resolution",
        "persisted": "persist_incident",
    }
    graph_node = node_map.get(last_node, "l1_resolution")

    try:
        workflow.update_state(config, state, as_node=graph_node)
        logger.debug("update_state as_node=%s OK", graph_node)
    except Exception as exc:
        logger.warning("update_state failed: %s — trying without as_node", exc)
        try:
            workflow.update_state(config, state)
        except Exception as exc2:
            logger.error("update_state (no as_node) also failed: %s", exc2)

    # ── Step 4: Stream from checkpoint (None = continue, not restart) ────────
    try:
        for event in workflow.stream(None, config=config):
            node_name = list(event.keys())[0] if event else None
            if node_name and node_name != "__end__":
                node_state = event[node_name]
                # Merge — handle conversation_history accumulation manually
                for k, v in node_state.items():
                    if k == "conversation_history":
                        existing = state.get("conversation_history", [])
                        incoming = v if isinstance(v, list) else []
                        existing_set = {
                            (m.get("role"), m.get("content")) for m in existing
                        }
                        new_msgs = [
                            m for m in incoming
                            if (m.get("role"), m.get("content")) not in existing_set
                        ]
                        state["conversation_history"] = existing + new_msgs
                    else:
                        state[k] = v
                logger.debug("Resume: node completed: %s", node_name)
            # Stop conditions
            if state.get("awaiting_user_input"):
                break
            if state.get("status") in ("RESOLVED", "ESCALATED"):
                break
    except Exception as exc:
        logger.error("Workflow resume stream error: %s", exc, exc_info=True)

    # ── Step 5: Persist to DB ─────────────────────────────────────────────────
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
