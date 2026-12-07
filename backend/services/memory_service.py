"""
Memory service: manages incident-specific conversational memory.
Combines LangGraph MemorySaver (in-session) with DB persistence (cross-restart).
"""
import logging
import re
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

_RESOLVED_RE = re.compile(
    r"\b(resolved|solved|fixed|sorted|works now|working now|working fine|it works|issue is gone|problem is gone)\b",
    re.I,
)
_NEGATED_RE = re.compile(
    r"\b(not|n't|never|still|nothing|unresolved|unsolved|unfixed|isn't|wasn't|doesn't|didn't)\b",
    re.I,
)


def looks_resolved(text: str) -> bool:
    """True if a short free-text message says the issue is fixed."""
    t = (text or "").strip()
    if not t or len(t) > 120 or "?" in t:
        return False
    return bool(_RESOLVED_RE.search(t)) and not _NEGATED_RE.search(t)


def build_initial_state(
    query: str,
    user_id: int,
    incident_id: str,
    thread_id: str,
) -> Dict[str, Any]:
    """Build the initial LangGraph state for a new incident."""
    return {
        "query": query,
        "user_id": user_id,
        "incident_id": incident_id,
        "thread_id": thread_id,
        "retrieved_documents": [],
        "context": "",
        "conversation_history": [{"role": "user", "content": query}],
        "l1_resolution": {},
        "user_resolved": None,
        "diagnostic_questions": [],
        "diagnostic_questions_text": "",
        "diagnostic_answers": [],
        "planned_questions": [],
        "asked_questions": [],
        "routing_decision": "",
        "routing_confidence": 0.0,
        "routing_reason": "",
        "missing_information": [],
        "l2_analysis": {},
        "l2_resolved": None,
        "l3_analysis": {},
        "l3_resolved": None,
        "human_handoff": False,
        "human_handoff_reason": "",
        "final_response": "",
        "status": "IN_PROGRESS",
        "resolution_level": "",
        "current_node": "start",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "diagnostic_round": 0,
        "max_diagnostic_rounds": 5,
    }


def restore_state_from_db(incident) -> Dict[str, Any]:
    """Reconstruct state dict from a persisted Incident ORM object."""
    return {
        "query": incident.user_query,
        "user_id": incident.user_id,
        "incident_id": incident.incident_id,
        "thread_id": incident.thread_id,
        "retrieved_documents": incident.retrieved_documents or [],
        "context": "",
        "conversation_history": incident.conversation_history or [],
        "l1_resolution": incident.l1_resolution or {},
        "user_resolved": None,
        "diagnostic_questions": incident.diagnostic_questions or [],
        "diagnostic_questions_text": "",
        "diagnostic_answers": incident.diagnostic_answers or [],
        "planned_questions": [q.get("question", "") for q in (incident.diagnostic_questions or [])],
        "asked_questions": [
            q.get("question_id", "") for q in (incident.diagnostic_questions or [])
        ],
        "routing_decision": incident.routing_decision or "",
        "routing_confidence": incident.routing_confidence or 0.0,
        "routing_reason": incident.routing_reason or "",
        "missing_information": incident.missing_information or [],
        "l2_analysis": incident.l2_analysis or {},
        "l2_resolved": incident.l2_resolved,
        "l3_analysis": incident.l3_analysis or {},
        "l3_resolved": incident.l3_resolved,
        "human_handoff": incident.human_handoff or False,
        "human_handoff_reason": incident.human_handoff_reason or "",
        "final_response": incident.final_response or "",
        "status": incident.status or "IN_PROGRESS",
        "resolution_level": incident.resolution_level or "",
        "current_node": (
            "l3_resolution" if incident.l3_analysis
            else "l2_resolution" if incident.l2_analysis
            else "diagnostics" if incident.diagnostic_questions
            else "l1_resolution"
        ),
        "awaiting_user_input": False,
        "user_input_type": "none",
        "diagnostic_round": len(incident.diagnostic_questions or []),
        "max_diagnostic_rounds": 5,
    }


def apply_user_verification(state: Dict[str, Any], resolved: bool) -> Dict[str, Any]:
    """
    Apply a YES/NO verification answer to the appropriate state field.

    Determines which level we are verifying by inspecting which resolution
    steps have been generated and which have already been answered:
      - If l3_analysis is populated and l3_resolved is None → L3 verification
      - Elif l2_analysis is populated and l2_resolved is None → L2 verification
      - Else → L1 verification (user_resolved)
    """
    updated = dict(state)

    current_node = state.get("current_node", "")
    l3_analysis = state.get("l3_analysis") or {}
    l2_analysis = state.get("l2_analysis") or {}
    l3_resolved = state.get("l3_resolved")
    l2_resolved = state.get("l2_resolved")
    user_resolved = state.get("user_resolved")

    if l3_analysis and l3_resolved is None:
        updated["l3_resolved"] = resolved
        logger.debug("apply_user_verification: setting l3_resolved=%s", resolved)
    elif l2_analysis and l2_resolved is None:
        updated["l2_resolved"] = resolved
        logger.debug("apply_user_verification: setting l2_resolved=%s", resolved)
    elif current_node == "l3_resolution":
        updated["l3_resolved"] = resolved
        logger.debug("apply_user_verification: setting l3_resolved=%s", resolved)
    elif current_node == "l2_resolution":
        updated["l2_resolved"] = resolved
        logger.debug("apply_user_verification: setting l2_resolved=%s", resolved)
    else:
        updated["user_resolved"] = resolved
        logger.debug("apply_user_verification: setting user_resolved=%s", resolved)

    updated["awaiting_user_input"] = False
    updated["user_input_type"] = "none"
    updated["current_node"] = "verification_resolved"
    answer_text = "Yes, resolved." if resolved else "No, not resolved."
    updated["conversation_history"] = updated.get("conversation_history", []) + [
        {"role": "user", "content": answer_text}
    ]
    return updated


def apply_diagnostic_answer(
    state: Dict[str, Any], answer: str
) -> Dict[str, Any]:
    """Record a diagnostic answer in the state."""
    updated = dict(state)
    questions = list(state.get("diagnostic_questions", []))
    answers = list(state.get("diagnostic_answers", []))

    # Find the most recently asked unanswered question
    unanswered = [q for q in questions if q.get("answer") is None]
    if unanswered:
        q = unanswered[-1]
        q_id = q.get("question_id", "")
        # Update question answer in place
        for i, question in enumerate(questions):
            if question.get("question_id") == q_id:
                questions[i] = dict(question)
                questions[i]["answer"] = answer
                break
        answers.append({"question_id": q_id, "answer": answer})

    updated["diagnostic_questions"] = questions
    updated["diagnostic_answers"] = answers
    updated["awaiting_user_input"] = False
    updated["user_input_type"] = "none"
    updated["conversation_history"] = updated.get("conversation_history", []) + [
        {"role": "user", "content": answer}
    ]
    return updated
