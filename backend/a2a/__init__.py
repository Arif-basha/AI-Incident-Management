"""
A2A (Agent-to-Agent) protocol package.
Implements Google's A2A spec: AgentCard descriptors, task requests/responses,
and discovery endpoints for L1, L2, and L3 agents.
"""
from backend.a2a.client import A2AClient
from backend.a2a.schemas import (
    AgentCard,
    AgentCapabilities,
    AgentSkill,
    TaskRequest,
    TaskResponse,
)
from backend.a2a.agent_cards import (
    AGENT_REGISTRY,
    L1_AGENT_CARD,
    L2_AGENT_CARD,
    L3_AGENT_CARD,
)

# Shared singleton client for inter-agent delegation
a2a_client = A2AClient()

__all__ = [
    "A2AClient",
    "a2a_client",
    "AgentCard",
    "AgentCapabilities",
    "AgentSkill",
    "TaskRequest",
    "TaskResponse",
    "AGENT_REGISTRY",
    "L1_AGENT_CARD",
    "L2_AGENT_CARD",
    "L3_AGENT_CARD",
]
