"""
A2A Protocol Pydantic schemas.

Implements Google's Agent-to-Agent (A2A) protocol data models:
  - AgentSkill   : a single capability an agent can perform
  - AgentCard    : JSON descriptor for a registered agent
  - TaskRequest  : A2A task invocation sent to an agent
  - TaskResponse : Structured response returned by an agent task endpoint
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AgentSkill(BaseModel):
    """A single capability / skill that an agent can perform."""
    id: str = Field(..., description="Unique skill identifier (snake_case)")
    name: str = Field(..., description="Human-readable skill name")
    description: str = Field(..., description="What this skill does")
    input_modes: List[str] = Field(default=["text"], description="Accepted input modalities")
    output_modes: List[str] = Field(default=["text"], description="Produced output modalities")
    tags: List[str] = Field(default_factory=list)


class AgentCapabilities(BaseModel):
    """Capability flags for an agent."""
    streaming: bool = False
    push_notifications: bool = False
    state_transition_history: bool = True


class AgentCard(BaseModel):
    """
    Google A2A AgentCard descriptor.
    Published at GET /agents/{agent_id} for discovery.
    """
    id: str = Field(..., description="Unique agent identifier (e.g. 'l1_agent')")
    name: str = Field(..., description="Display name of the agent")
    description: str = Field(..., description="What this agent does")
    version: str = Field(default="1.0.0", description="Agent version")
    url: str = Field(..., description="Base URL where this agent accepts A2A task requests")
    capabilities: AgentCapabilities = Field(default_factory=AgentCapabilities)
    skills: List[AgentSkill] = Field(default_factory=list)
    input_modes: List[str] = Field(default=["text"])
    output_modes: List[str] = Field(default=["text"])
    provider: Optional[str] = Field(default="AI Incident Management")
    documentation_url: Optional[str] = None


class TaskStatus(str):
    SUBMITTED = "submitted"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskRequest(BaseModel):
    """
    A2A task request sent from one agent to another.
    Carries the incident context needed by the receiving agent.
    """
    id: str = Field(..., description="Unique task ID (UUID)")
    agent_id: str = Field(..., description="Target agent ID (e.g. 'l2_agent')")
    input: str = Field(..., description="Natural-language task description / user query")
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Full incident context (state fields) passed between agents",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Optional metadata")


class TaskResponse(BaseModel):
    """
    A2A task response returned by the receiving agent endpoint.
    """
    id: str = Field(..., description="Same task ID as the request")
    agent_id: str = Field(..., description="Responding agent ID")
    status: str = Field(default="completed", description="Task status")
    output: Dict[str, Any] = Field(
        default_factory=dict,
        description="Agent output — resolution dict matching LangGraph state schema",
    )
    error: Optional[str] = Field(default=None, description="Error message if status is 'failed'")
    metadata: Dict[str, Any] = Field(default_factory=dict)
