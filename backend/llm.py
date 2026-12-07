"""
Shared LLM access.

One cached client per tier so no request pays client-construction cost, and
every call has a tight max_tokens cap (output length drives latency).

Tiers:
  fast  - cheap/quick model for question generation and L1
  smart - stronger model for L2 / L3 reasoning
"""
import json
import logging
from functools import lru_cache
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)

_MAX_TOKENS = {"fast": 500, "smart": 700}


def _model_for(tier: str) -> str:
    from backend.config import get_settings
    s = get_settings()
    override = s.llm_model_fast if tier == "fast" else s.llm_model_smart
    return override or s.llm_model


@lru_cache(maxsize=4)
def get_llm(tier: str = "smart"):
    from backend.config import get_settings
    settings = get_settings()
    model = _model_for(tier)
    max_tokens = _MAX_TOKENS.get(tier, 600)

    if settings.anthropic_api_key:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model,
            temperature=0.2,
            api_key=settings.anthropic_api_key,
            base_url=settings.anthropic_base_url or None,
            max_tokens=max_tokens,
            timeout=60,
            max_retries=1,
        )
    if settings.openai_api_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=0.2, openai_api_key=settings.openai_api_key,
                          max_tokens=max_tokens, timeout=60)
    try:
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(model="llama3.2", temperature=0.2)
    except Exception:
        raise RuntimeError("No LLM configured. Set ANTHROPIC_API_KEY in .env.")


def _text(response) -> str:
    raw = response.content
    if isinstance(raw, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in raw).strip()
    return str(raw).strip()


def parse_json(content: str) -> Dict[str, Any]:
    """Parse a JSON object out of an LLM reply (handles code fences / stray text)."""
    content = content.strip()
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start, end = content.find("{"), content.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(content[start:end])
        raise


def call_json(system_prompt: str, user_prompt: str, tier: str = "smart") -> Dict[str, Any]:
    """Single LLM call that returns a parsed JSON object."""
    response = get_llm(tier).invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ])
    return parse_json(_text(response))


def warm_up() -> None:
    """Pre-load heavy resources at startup so the first user request is fast."""
    try:
        from backend.rag.vectorstore import get_vectorstore
        vs = get_vectorstore()
        vs.similarity_search("warm up", k=1)  # loads the embedding model
        logger.info("Warm-up complete: vector store + embeddings ready")
    except Exception as exc:
        logger.warning("Warm-up skipped: %s", exc)
    try:
        get_llm("fast")
        get_llm("smart")
    except Exception as exc:
        logger.warning("LLM warm-up skipped: %s", exc)
