"""
CrewAI L1 crew — Level 1 first-response IT support agent.

Replaces the raw _call_llm_json() call in l1_resolution_node.
The crew wraps a single Agent + Task. LangGraph passes the incident context
and receives back a dict matching the existing L1 resolution schema.
"""
import json
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

# ── Fallback result (used when CrewAI / LLM is unavailable) ──
_L1_FALLBACK = {
    "root_cause_hypothesis": "Unable to determine root cause — AI service unavailable",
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


def _parse_crew_output(raw: str) -> Dict[str, Any]:
    """
    Parse JSON from the CrewAI crew output string.
    Handles markdown code fences and bare JSON objects.
    """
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


def run_l1_crew(state_context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run the L1 CrewAI crew for basic first-response troubleshooting.

    Args:
        state_context: Dict containing at least 'query' and optionally 'context' (RAG text).

    Returns:
        Dict matching the L1 resolution schema expected by LangGraph state.
    """
    query = state_context.get("query", "")
    rag_context = state_context.get("context", "No knowledge base context available.")

    from backend.crews.runner import run_agent
    from backend.graph.prompts import L1_SYSTEM_PROMPT, L1_USER_PROMPT
    return run_agent("L1Agent", "fast", L1_SYSTEM_PROMPT,
                     L1_USER_PROMPT.format(query=query, context=rag_context), _L1_FALLBACK)
