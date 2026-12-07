"""
Direct single-call runner shared by the L1 / L2 / L3 agents.

Each agent used to build a CrewAI Agent + Task + Crew per request (extra prompt
overhead and bookkeeping for what is one LLM call). This calls the LLM once with
the same prompts and returns the parsed JSON, or the fallback on any failure.
"""
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def run_agent(name: str, tier: str, system_prompt: str, user_prompt: str,
              fallback: Dict[str, Any]) -> Dict[str, Any]:
    try:
        from backend.llm import call_json
        result = call_json(system_prompt, user_prompt, tier=tier)
        logger.info("[%s] completed. confidence=%s", name, result.get("confidence"))
        return result
    except Exception as exc:
        logger.error("[%s] failed, using fallback: %s", name, exc)
        return dict(fallback)
