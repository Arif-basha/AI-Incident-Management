"""
A2A FastAPI router — agent discovery and task endpoints.

Registers the following routes on the main FastAPI app:
  GET  /agents                → list all AgentCards
  GET  /agents/{agent_id}     → single AgentCard (discovery)
  POST /agents/{agent_id}/tasks → receive an A2A TaskRequest, run the agent, return TaskResponse

The task endpoint dispatches to the appropriate CrewAI crew runner.
Each crew runner receives the full incident context dict and returns a result dict
matching the LangGraph state schema for its resolution level.
"""
import logging
import uuid

from fastapi import APIRouter, HTTPException, status

from backend.a2a.schemas import AgentCard, TaskRequest, TaskResponse
from backend.a2a.agent_cards import AGENT_REGISTRY

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agents", tags=["A2A Agents"])


# ─────────────────────────────────────────────
# Delegation safety guard
# ─────────────────────────────────────────────
# Maximum delegation chain depth to prevent infinite agent-to-agent loops.
# L1 → L2 → L3 is the max automatic escalation: delegation_count 0, 1, 2.
MAX_DELEGATION_COUNT = 2

# Allowed delegation transitions for the progressive agent chain.
# Prevents L3 → L1/L2, L2 → L1, L1 → L1, or any other non-progressive path.
_ALLOWED_DELEGATIONS = {
    "l1_agent": "l2_agent",
    "l2_agent": "l3_agent",
    # l3_agent has no outbound A2A delegation — human handoff is the only path
}


def _validate_delegation(agent_id: str, task: TaskRequest) -> str | None:
    """
    Prevent infinite or backwards delegation.

    Returns an error_code string if the delegation is invalid, None otherwise.
    Rules:
      - delegation_count must not exceed MAX_DELEGATION_COUNT
      - source_agent → target_agent must follow the allowed chain (L1→L2→L3)
    """
    metadata = task.metadata or {}
    delegation_count = metadata.get("delegation_count", 0)
    source_agent = metadata.get("source_agent", "")

    if delegation_count > MAX_DELEGATION_COUNT:
        return "MAX_DELEGATION_EXCEEDED"

    # If there is a source agent, verify the chain is progressive
    if source_agent:
        expected_target = _ALLOWED_DELEGATIONS.get(source_agent)
        if expected_target is not None and agent_id != expected_target:
            return "INVALID_DELEGATION"

    return None


# ─────────────────────────────────────────────
# Discovery endpoints
# ─────────────────────────────────────────────
@router.get("", summary="List all registered A2A agent cards")
def list_agents():
    """Return all AgentCard descriptors for discovery."""
    return {
        "agents": [card.model_dump() for card in AGENT_REGISTRY.values()],
        "count": len(AGENT_REGISTRY),
    }


@router.get("/{agent_id}", response_model=AgentCard, summary="Get a single agent card")
def get_agent(agent_id: str):
    """Return the AgentCard for a specific agent by its ID."""
    card = AGENT_REGISTRY.get(agent_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' not found. Available: {list(AGENT_REGISTRY.keys())}",
        )
    return card


# ─────────────────────────────────────────────
# Task endpoint — receives and processes A2A tasks
# ─────────────────────────────────────────────
@router.post(
    "/{agent_id}/tasks",
    response_model=TaskResponse,
    summary="Send an A2A task request to an agent",
)
def submit_task(agent_id: str, task: TaskRequest):
    """
    Accept an A2A TaskRequest, delegate to the appropriate CrewAI crew,
    and return a TaskResponse with the agent's output.

    The context dict carries the full incident state fields needed by the crew.
    Each crew returns a dict matching the LangGraph state schema for its level:
      - L1: root_cause_hypothesis, confidence, resolution_steps, ...
      - L2: root_cause_analysis, confidence, resolution_steps, ...
      - L3: root_cause, confidence, recommended_actions, ...

    Delegation safety:
      - delegation_count is capped at MAX_DELEGATION_COUNT (2 → L1→L2→L3 max)
      - Source→target transitions must follow the progressive chain L1→L2→L3
    """
    if agent_id not in AGENT_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' not found.",
        )

    # --- Delegation safety guard ---
    error_code = _validate_delegation(agent_id, task)
    if error_code:
        logger.warning(
            "[A2A] Delegation blocked: agent='%s' task='%s' reason=%s",
            agent_id, task.id, error_code,
        )
        return TaskResponse(
            id=task.id,
            agent_id=agent_id,
            status="failed",
            output={},
            error=f"Delegation blocked: {error_code}",
            metadata={
                "error_code": error_code,
                "target_agent": agent_id,
                "delegation_count": (task.metadata or {}).get("delegation_count", 0),
            },
        )

    logger.info("[A2A] Task %s received for agent '%s'", task.id, agent_id)

    try:
        output = _dispatch_to_crew(agent_id, task)
        return TaskResponse(
            id=task.id,
            agent_id=agent_id,
            status="completed",
            output=output,
            metadata={
                **(task.metadata or {}),
                "target_agent": agent_id,
                "source_agent": task.metadata.get("source_agent", "langgraph") if task.metadata else "langgraph",
            },
        )
    except Exception as exc:
        logger.error("[A2A] Task %s failed for agent '%s': %s", task.id, agent_id, exc)
        return TaskResponse(
            id=task.id,
            agent_id=agent_id,
            status="failed",
            output={},
            error=f"{type(exc).__name__}:{str(exc)[:300]}",
            metadata={
                "error_code": "CREW_FAILURE" if "crew" in type(exc).__name__.lower() else "AGENT_ERROR",
                "target_agent": agent_id,
            },
        )


def _dispatch_to_crew(agent_id: str, task: TaskRequest) -> dict:
    """Route the A2A task to the correct CrewAI crew runner."""
    context = dict(task.context)
    # Inject the task input as the query if not already present
    if not context.get("query"):
        context["query"] = task.input

    # Inject metadata for delegation chain tracking
    if task.metadata:
        context["_a2a_metadata"] = task.metadata

    if agent_id == "l1_agent":
        from backend.crews.l1_crew import run_l1_crew
        return run_l1_crew(context)
    elif agent_id == "l2_agent":
        from backend.crews.l2_crew import run_l2_crew
        return run_l2_crew(context)
    elif agent_id == "l3_agent":
        from backend.crews.l3_crew import run_l3_crew
        return run_l3_crew(context)
    else:
        raise ValueError(f"No crew registered for agent '{agent_id}'")
