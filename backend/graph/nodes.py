"""
LangGraph node implementations.
L1 = basic steps → L2 = specialist (uses diagnostic answers) → L3 = expert
"""
import json
import logging
from typing import Any, Dict, List

from backend.graph.state import IncidentState
from backend.graph.prompts import (
    L1_SYSTEM_PROMPT, L1_USER_PROMPT,
    DIAGNOSTIC_SYSTEM_PROMPT, DIAGNOSTIC_USER_PROMPT,
    ROUTING_SYSTEM_PROMPT, ROUTING_USER_PROMPT,
    L2_SYSTEM_PROMPT, L2_USER_PROMPT,
    L3_SYSTEM_PROMPT, L3_USER_PROMPT,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# LLM helper
# ─────────────────────────────────────────────
def _get_llm(temperature: float = 0.3):
    from backend.config import get_settings
    settings = get_settings()
    if settings.openai_api_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.llm_model,
            temperature=temperature,
            openai_api_key=settings.openai_api_key,
        )
    try:
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(model="llama3.2", temperature=temperature)
    except Exception:
        raise RuntimeError("No LLM configured. Set OPENAI_API_KEY in .env.")


def _call_llm_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    from langchain_core.messages import SystemMessage, HumanMessage
    llm = _get_llm()
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ])
    content = response.content.strip()
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(content[start:end])
        raise


# ─────────────────────────────────────────────
# Formatting helpers (used by incident_service too)
# ─────────────────────────────────────────────
def _format_diagnostic_qa(questions: List[Dict], answers: List[Dict]) -> str:
    if not questions:
        return "No diagnostic questions asked yet."
    answer_map = {a["question_id"]: a["answer"] for a in answers}
    lines = []
    for q in questions:
        ans = answer_map.get(q.get("question_id", "")) or q.get("answer") or "Not answered"
        lines.append(f"Q: {q['question']}\nA: {ans}")
    return "\n\n".join(lines)


def _format_l1_summary(l1: Dict) -> str:
    if not l1:
        return "No L1 resolution attempted."
    steps = "\n".join(f"  - {s}" for s in l1.get("resolution_steps", []))
    return f"Root cause hypothesis: {l1.get('root_cause_hypothesis', 'N/A')}\nSteps tried:\n{steps}"


def _format_l2_summary(l2: Dict) -> str:
    if not l2:
        return "No L2 resolution attempted."
    steps = "\n".join(f"  - {s}" for s in l2.get("resolution_steps", []))
    return f"Root cause analysis: {l2.get('root_cause_analysis', 'N/A')}\nSteps tried:\n{steps}"


def _format_l3_summary(l3: Dict) -> str:
    if not l3:
        return "No L3 resolution attempted."
    actions = "\n".join(f"  - {a}" for a in l3.get("recommended_actions", []))
    return f"Expert root cause: {l3.get('root_cause', 'N/A')}\nActions tried:\n{actions}"


# ─────────────────────────────────────────────
# Node: RAG retrieval
# ─────────────────────────────────────────────
def rag_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[RAG] Retrieving for: %.60s", state["query"])
    try:
        from backend.rag.retriever import retrieve_documents, format_context
        docs = retrieve_documents(state["query"], k=6)
        doc_list = [{"content": d.page_content, "source": d.metadata.get("source", ""), "ci_subcat": d.metadata.get("ci_subcat", "")} for d in docs]
        context = format_context(docs)
    except Exception as exc:
        logger.error("[RAG] Failed: %s", exc)
        doc_list = []
        context = "Knowledge base temporarily unavailable."

    return {
        "retrieved_documents": doc_list,
        "context": context,
        "current_node": "rag",
        "conversation_history": [{"role": "system", "content": f"Retrieved {len(doc_list)} relevant records."}],
    }


# ─────────────────────────────────────────────
# Node: L1 Resolution — basic steps
# ─────────────────────────────────────────────
def l1_resolution_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[L1] Generating basic resolution")
    try:
        result = _call_llm_json(
            L1_SYSTEM_PROMPT,
            L1_USER_PROMPT.format(query=state["query"], context=state.get("context", "")),
        )
    except Exception as exc:
        logger.error("[L1] LLM failed: %s", exc)
        result = {
            "root_cause_hypothesis": "Unable to determine root cause — LLM unavailable",
            "confidence": 0.0,
            "resolution_steps": [
                "Step 1: Restart the affected application or device.",
                "Step 2: Check your internet/network connection.",
                "Step 3: Log out and log back in.",
                "Step 4: Clear browser cache if web-based.",
                "Step 5: Contact IT support if issue persists.",
            ],
            "verification_steps": ["Confirm if the issue is now resolved."],
            "summary": "Here are some basic steps to try first.",
        }

    steps_text = "\n".join(f"{i+1}. {s}" for i, s in enumerate(result.get("resolution_steps", [])))
    display = (
        f"**I've found relevant information from our ITSM knowledge base.**\n\n"
        f"{result.get('summary', '')}\n\n"
        f"**Please try these steps:**\n\n{steps_text}\n\n"
        f"---\n**Did these steps resolve your issue?**"
    )

    return {
        "l1_resolution": result,
        "current_node": "l1_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "user_resolved": None,
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Diagnostics — one question at a time
# ─────────────────────────────────────────────
def diagnostics_node(state: IncidentState) -> Dict[str, Any]:
    import uuid as _uuid
    diagnostic_round = state.get("diagnostic_round", 0) + 1
    logger.info("[DIAGNOSTICS] Round %d", diagnostic_round)

    prev_questions = state.get("diagnostic_questions", [])
    prev_answers = state.get("diagnostic_answers", [])
    asked = state.get("asked_questions", [])

    # Build list of already-asked question texts for deduplication
    asked_texts = {q.get("question", "").lower().strip() for q in prev_questions}
    previous_qa = _format_diagnostic_qa(prev_questions, prev_answers)

    fallback_questions = [
        "Can you describe exactly what error message or behaviour you are seeing?",
        "Does the issue occur on all devices or just one specific device?",
        "When did this issue first start? Was there a recent update or change?",
        "Can you access other services or websites when this issue occurs?",
        "Have you tried restarting the affected device or service?",
    ]

    try:
        result = _call_llm_json(
            DIAGNOSTIC_SYSTEM_PROMPT.replace("{round}", str(diagnostic_round)),
            DIAGNOSTIC_USER_PROMPT.format(
                query=state["query"],
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                previous_qa=previous_qa,
            ),
        )
        q_id = result.get("question_id", f"diag_{diagnostic_round}_{_uuid.uuid4().hex[:6]}")
        question_text = result.get("question", "Can you provide more details?")
    except Exception as exc:
        logger.error("[DIAGNOSTICS] LLM failed: %s", exc)
        # Pick an unused fallback question
        question_text = next(
            (q for q in fallback_questions if q.lower() not in asked_texts),
            f"Please provide additional detail about the issue (round {diagnostic_round}).",
        )
        q_id = f"diag_{diagnostic_round}_{_uuid.uuid4().hex[:6]}"

    # Force unique question_id if LLM returned a duplicate ID
    if q_id in asked:
        q_id = f"{q_id}_{diagnostic_round}"

    # If LLM returned a duplicate question text, pick an unused fallback
    if question_text.lower().strip() in asked_texts:
        question_text = next(
            (q for q in fallback_questions if q.lower() not in asked_texts),
            f"Can you share any other relevant details about the issue? (round {diagnostic_round})",
        )

    # Build updated questions list
    updated_questions = list(prev_questions)
    updated_questions.append({"question_id": q_id, "question": question_text, "answer": None})

    intro = (
        "**I need to ask you a few questions to better diagnose the issue.**"
        if diagnostic_round == 1
        else "**Based on your answer, I have one more question.**"
    )
    display = f"{intro}\n\n**Question {diagnostic_round}:** {question_text}"

    return {
        "diagnostic_questions": updated_questions,
        "diagnostic_questions_text": question_text,
        "diagnostic_round": diagnostic_round,
        "asked_questions": asked + [q_id],
        "current_node": "diagnostics",
        "awaiting_user_input": True,
        "user_input_type": "diagnostic",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Routing decision
# ─────────────────────────────────────────────
def routing_decision_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[ROUTING] Deciding next step")
    current_round = state.get("diagnostic_round", 0)
    max_rounds = state.get("max_diagnostic_rounds", 3)

    try:
        result = _call_llm_json(
            ROUTING_SYSTEM_PROMPT.format(max_rounds=max_rounds),
            ROUTING_USER_PROMPT.format(
                query=state["query"],
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                diagnostic_qa=_format_diagnostic_qa(
                    state.get("diagnostic_questions", []),
                    state.get("diagnostic_answers", []),
                ),
                current_round=current_round,
                max_rounds=max_rounds,
            ),
        )
    except Exception as exc:
        logger.error("[ROUTING] LLM failed: %s", exc)
        result = {"routing_decision": "L2", "confidence": 0.5, "reason": "Routing error — defaulting to L2", "missing_information": []}

    return {
        "routing_decision": result.get("routing_decision", "L2"),
        "routing_confidence": float(result.get("confidence", 0.5)),
        "routing_reason": result.get("reason", ""),
        "missing_information": result.get("missing_information", []),
        "current_node": "routing_decision",
        "awaiting_user_input": False,
        "user_input_type": "none",
    }


# ─────────────────────────────────────────────
# Node: L2 Resolution — IT Support Specialist
# ─────────────────────────────────────────────
def l2_resolution_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[L2] Generating specialist resolution")

    diagnostic_qa = _format_diagnostic_qa(
        state.get("diagnostic_questions", []),
        state.get("diagnostic_answers", []),
    )

    try:
        result = _call_llm_json(
            L2_SYSTEM_PROMPT,
            L2_USER_PROMPT.format(
                query=state["query"],
                context=state.get("context", ""),
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                diagnostic_qa=diagnostic_qa,
                routing_reason=state.get("routing_reason", ""),
            ),
        )
    except Exception as exc:
        logger.error("[L2] LLM failed: %s", exc)
        result = {
            "root_cause_analysis": "Unable to generate L2 analysis — LLM unavailable",
            "confidence": 0.0,
            "resolution_steps": [
                "Step 1: Collect detailed system and application logs.",
                "Step 2: Check event viewer / syslog for related errors.",
                "Step 3: Verify service dependencies and configurations.",
                "Step 4: Contact your system administrator.",
            ],
            "verification_steps": ["Confirm if the issue is now resolved."],
            "summary": "Based on your answers, I have prepared more advanced troubleshooting steps.",
        }

    steps_text = "\n".join(f"{i+1}. {s}" for i, s in enumerate(result.get("resolution_steps", [])))
    display = (
        f"**Based on the information you provided, I am escalating to Level 2 specialist support.**\n\n"
        f"{result.get('summary', '')}\n\n"
        f"**Specialist resolution steps:**\n\n{steps_text}\n\n"
        f"---\n**Did these steps resolve your issue?**"
    )

    return {
        "l2_analysis": result,
        "l2_resolved": None,
        "current_node": "l2_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: L3 Resolution — IT Expert
# ─────────────────────────────────────────────
def l3_resolution_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[L3] Generating expert resolution")

    diagnostic_qa = _format_diagnostic_qa(
        state.get("diagnostic_questions", []),
        state.get("diagnostic_answers", []),
    )

    try:
        result = _call_llm_json(
            L3_SYSTEM_PROMPT,
            L3_USER_PROMPT.format(
                query=state["query"],
                context=state.get("context", ""),
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                diagnostic_qa=diagnostic_qa,
                l2_summary=_format_l2_summary(state.get("l2_analysis", {})),
            ),
        )
    except Exception as exc:
        logger.error("[L3] LLM failed: %s", exc)
        result = {
            "root_cause": "Complex issue requiring expert investigation",
            "confidence": 0.3,
            "advanced_diagnostics": ["Collect full diagnostic bundle"],
            "recommended_actions": [
                "Action 1: Engage vendor or specialist team.",
                "Action 2: Schedule a maintenance window for deep investigation.",
                "Action 3: Implement a temporary workaround if available.",
            ],
            "verification_steps": ["Confirm with specialist after actions."],
            "human_handoff_required": False,
            "human_handoff_reason": "",
            "summary": "I have applied our most advanced expert troubleshooting steps.",
        }

    actions_text = "\n".join(f"{i+1}. {a}" for i, a in enumerate(result.get("recommended_actions", [])))
    display = (
        f"**I am now escalating to Level 3 Expert Analysis — our highest level of support.**\n\n"
        f"{result.get('summary', '')}\n\n"
        f"**Expert recommended actions:**\n\n{actions_text}\n\n"
        f"---\n**Did these expert steps resolve your issue?**"
    )

    return {
        "l3_analysis": result,
        "l3_resolved": None,
        "current_node": "l3_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Human Handoff
# ─────────────────────────────────────────────
def human_handoff_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[HUMAN HANDOFF] Escalating incident: %s", state.get("incident_id"))

    l3 = state.get("l3_analysis", {})
    reason = (
        l3.get("human_handoff_reason", "")
        or state.get("routing_reason", "")
        or "Issue could not be resolved at L1, L2, or L3. Requires human specialist intervention."
    )
    ai_confidence = float(l3.get("confidence", state.get("routing_confidence", 0.2)))

    # Build a readable summary of everything that happened
    diagnostic_qa = _format_diagnostic_qa(
        state.get("diagnostic_questions", []),
        state.get("diagnostic_answers", []),
    )

    summary_parts = [
        f"**INCIDENT ESCALATED TO HUMAN SUPPORT**\n",
        f"**Issue:** {state.get('query', '')}",
        f"\n**L1 Steps Tried:**\n{_format_l1_summary(state.get('l1_resolution', {}))}",
    ]
    if diagnostic_qa and diagnostic_qa != "No diagnostic questions asked yet.":
        summary_parts.append(f"\n**Diagnostic Information Collected:**\n{diagnostic_qa}")
    if state.get("l2_analysis"):
        summary_parts.append(f"\n**L2 Steps Tried:**\n{_format_l2_summary(state.get('l2_analysis', {}))}")
    if state.get("l3_analysis"):
        summary_parts.append(f"\n**L3 Steps Tried:**\n{_format_l3_summary(state.get('l3_analysis', {}))}")
    summary_parts.append(f"\n**Escalation Reason:** {reason}")

    full_summary = "\n".join(summary_parts)

    display = (
        f"**I was unable to resolve this issue through automated troubleshooting.**\n\n"
        f"This incident has been escalated to our human support team. "
        f"A specialist will review the full history and contact you shortly.\n\n"
        f"**Incident ID:** `{state.get('incident_id', 'N/A')}`\n\n"
        f"The support team has been provided with:\n"
        f"- Your original issue description\n"
        f"- All L1, L2, and L3 troubleshooting steps that were tried\n"
        f"- All diagnostic information you provided\n"
        f"- The reason for escalation\n\n"
        f"**Escalation reason:** {reason}"
    )

    return {
        "human_handoff": True,
        "human_handoff_reason": reason,
        "status": "ESCALATED",
        "resolution_level": "HUMAN_HANDOFF",
        "current_node": "human_handoff",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "final_response": display,
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Final response (resolved)
# ─────────────────────────────────────────────
def generate_final_response_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[FINAL] Generating success response")

    if state.get("l3_resolved"):
        level, msg = "L3", "**Excellent! The Level 3 expert steps resolved your issue!**"
    elif state.get("l2_resolved"):
        level, msg = "L2", "**Great! The Level 2 specialist steps resolved your issue!**"
    else:
        level, msg = "L1", "**Great! The basic troubleshooting steps resolved your issue!**"

    final = (
        f"{msg}\n\n"
        f"Your incident has been marked as **RESOLVED** (resolved at {level} support).\n\n"
        f"Incident ID: `{state.get('incident_id', 'N/A')}`\n\n"
        f"If you encounter this issue again, you can refer back to this incident for the solution."
    )

    return {
        "final_response": final,
        "status": "RESOLVED",
        "resolution_level": level,
        "current_node": "final_response",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "conversation_history": [{"role": "assistant", "content": final}],
    }


# ─────────────────────────────────────────────
# Node: Persist incident to DB
# ─────────────────────────────────────────────
def persist_incident_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[PERSIST] Saving incident: %s", state.get("incident_id"))
    try:
        from backend.database.connection import SessionLocal
        from backend.database.repository import (
            get_incident_by_id, update_incident, create_handoff
        )
        from backend.database.models import HumanHandoff

        db = SessionLocal()
        try:
            incident = get_incident_by_id(db, state["incident_id"])
            if incident:
                update_incident(
                    db, state["incident_id"],
                    retrieved_documents=state.get("retrieved_documents", []),
                    l1_resolution=state.get("l1_resolution", {}),
                    diagnostic_questions=state.get("diagnostic_questions", []),
                    diagnostic_answers=state.get("diagnostic_answers", []),
                    routing_decision=state.get("routing_decision", ""),
                    routing_confidence=state.get("routing_confidence", 0.0),
                    routing_reason=state.get("routing_reason", ""),
                    missing_information=state.get("missing_information", []),
                    l2_analysis=state.get("l2_analysis", {}),
                    l2_resolved=state.get("l2_resolved"),
                    l3_analysis=state.get("l3_analysis", {}),
                    l3_resolved=state.get("l3_resolved"),
                    human_handoff=state.get("human_handoff", False),
                    human_handoff_reason=state.get("human_handoff_reason", ""),
                    final_response=state.get("final_response", ""),
                    conversation_history=state.get("conversation_history", []),
                    status=state.get("status", "IN_PROGRESS"),
                    resolution_level=state.get("resolution_level", ""),
                )
                if state.get("human_handoff") and not incident.handoff:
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
                    create_handoff(db, handoff)
        finally:
            db.close()
    except Exception as exc:
        logger.error("[PERSIST] Failed: %s", exc)
    return {"current_node": "persisted"}
