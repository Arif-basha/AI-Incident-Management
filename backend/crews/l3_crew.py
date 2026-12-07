"""
CrewAI L3 crew — Level 3 IT Expert agent.

Replaces the raw _call_llm_json() call in l3_resolution_node.
Handles complex escalations where both L1 and L2 could not resolve the issue.
"""
import json
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

_L3_FALLBACK = {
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


def _parse_crew_output(raw: str) -> Dict[str, Any]:
    content = raw.strip()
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


def _format_diagnostic_qa(questions: list, answers: list) -> str:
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


def run_l3_crew(state_context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run the L3 CrewAI crew for expert-level incident resolution.

    Args:
        state_context: Dict containing 'query', 'context', 'l1_resolution',
                       'diagnostic_questions', 'diagnostic_answers', 'l2_analysis'.

    Returns:
        Dict matching the L3 analysis schema expected by LangGraph state.
    """
    query = state_context.get("query", "")
    rag_context = state_context.get("context", "No knowledge base context available.")
    l1_summary = _format_l1_summary(state_context.get("l1_resolution", {}))
    diagnostic_qa = _format_diagnostic_qa(
        state_context.get("diagnostic_questions", []),
        state_context.get("diagnostic_answers", []),
    )
    l2_summary = _format_l2_summary(state_context.get("l2_analysis", {}))

    from backend.crews.runner import run_agent
    from backend.graph.prompts import L3_SYSTEM_PROMPT, L3_USER_PROMPT
    return run_agent("L3Agent", "smart", L3_SYSTEM_PROMPT,
                     L3_USER_PROMPT.format(query=query, context=rag_context, l1_summary=l1_summary,
                                           diagnostic_qa=diagnostic_qa, l2_summary=l2_summary),
                     _L3_FALLBACK)
