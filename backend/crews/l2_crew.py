"""
CrewAI L2 crew — Level 2 IT Support Specialist agent.

Replaces the raw _call_llm_json() call in l2_resolution_node.
Receives incident context including diagnostic Q&A from L1/diagnostics nodes
and performs targeted specialist analysis.
"""
import json
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

_L2_FALLBACK = {
    "root_cause_analysis": "Unable to generate L2 analysis — AI service unavailable",
    "confidence": 0.0,
    "resolution_steps": [
        "Step 1: Collect detailed system and application logs.",
        "Step 2: Check event viewer / syslog for related errors.",
        "Step 3: Verify service dependencies and configurations.",
        "Step 4: Contact your system administrator.",
    ],
    "verification_steps": ["Confirm if the issue is now resolved."],
    "summary": "Based on your answers, here are more advanced troubleshooting steps.",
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


def run_l2_crew(state_context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run the L2 CrewAI crew for specialist incident analysis.

    Args:
        state_context: Dict containing 'query', 'context' (RAG), 'l1_resolution',
                       'diagnostic_questions', 'diagnostic_answers', 'routing_reason'.

    Returns:
        Dict matching the L2 analysis schema expected by LangGraph state.
    """
    query = state_context.get("query", "")
    rag_context = state_context.get("context", "No knowledge base context available.")
    l1_summary = _format_l1_summary(state_context.get("l1_resolution", {}))
    diagnostic_qa = _format_diagnostic_qa(
        state_context.get("diagnostic_questions", []),
        state_context.get("diagnostic_answers", []),
    )
    routing_reason = state_context.get("routing_reason", "Escalated from L1.")

    from backend.crews.runner import run_agent
    from backend.graph.prompts import L2_SYSTEM_PROMPT, L2_USER_PROMPT
    return run_agent("L2Agent", "smart", L2_SYSTEM_PROMPT,
                     L2_USER_PROMPT.format(query=query, context=rag_context, l1_summary=l1_summary,
                                           diagnostic_qa=diagnostic_qa, routing_reason=routing_reason),
                     _L2_FALLBACK)
