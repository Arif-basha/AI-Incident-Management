"""
A2A AgentCard definitions for L1, L2, and L3 incident-management agents.

Each card follows the Google A2A spec and is served at the /agents/{id} discovery endpoint.
"""
from backend.a2a.schemas import AgentCard, AgentSkill, AgentCapabilities

# ─────────────────────────────────────────────
# L1 Agent Card
# ─────────────────────────────────────────────
L1_AGENT_CARD = AgentCard(
    id="l1_agent",
    name="L1 IT Support Agent",
    description=(
        "Level 1 first-response IT support agent. Handles basic troubleshooting steps "
        "for common IT incidents using RAG-enhanced knowledge from 46k+ ITSM records. "
        "Provides clear, numbered resolution steps and requests user verification."
    ),
    version="1.0.0",
    url="http://127.0.0.1:8000/agents/l1_agent/tasks",
    capabilities=AgentCapabilities(
        streaming=False,
        push_notifications=False,
        state_transition_history=True,
    ),
    skills=[
        AgentSkill(
            id="basic_troubleshooting",
            name="Basic Troubleshooting",
            description="Generate basic, user-friendly troubleshooting steps for common IT issues.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["l1", "troubleshooting", "first-response"],
        ),
        AgentSkill(
            id="rag_search",
            name="Knowledge Base Search",
            description="Search the ITSM knowledge base for relevant historical incident resolutions.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["rag", "knowledge-base", "search"],
        ),
    ],
    input_modes=["text"],
    output_modes=["text"],
    provider="AI Incident Management",
)

# ─────────────────────────────────────────────
# L2 Agent Card
# ─────────────────────────────────────────────
L2_AGENT_CARD = AgentCard(
    id="l2_agent",
    name="L2 IT Support Specialist Agent",
    description=(
        "Level 2 specialist IT support agent. Receives escalated incidents from L1 along with "
        "diagnostic Q&A context. Performs deeper root-cause analysis and provides targeted, "
        "technical resolution steps based on collected diagnostic information."
    ),
    version="1.0.0",
    url="http://127.0.0.1:8000/agents/l2_agent/tasks",
    capabilities=AgentCapabilities(
        streaming=False,
        push_notifications=False,
        state_transition_history=True,
    ),
    skills=[
        AgentSkill(
            id="specialist_analysis",
            name="Specialist Root-Cause Analysis",
            description="Perform specialist-level analysis using diagnostic Q&A context.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["l2", "specialist", "root-cause"],
        ),
        AgentSkill(
            id="diagnostic_interpretation",
            name="Diagnostic Answer Interpretation",
            description="Interpret and synthesise diagnostic answers to form a resolution.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["diagnostics", "analysis"],
        ),
    ],
    input_modes=["text"],
    output_modes=["text"],
    provider="AI Incident Management",
)

# ─────────────────────────────────────────────
# L3 Agent Card
# ─────────────────────────────────────────────
L3_AGENT_CARD = AgentCard(
    id="l3_agent",
    name="L3 IT Expert Agent",
    description=(
        "Level 3 expert IT agent — the highest escalation tier. Handles complex incidents "
        "where both L1 and L2 could not resolve the issue. Provides advanced diagnostics, "
        "expert root-cause analysis, and recommended actions. May trigger human handoff "
        "for issues requiring physical access or vendor escalation."
    ),
    version="1.0.0",
    url="http://127.0.0.1:8000/agents/l3_agent/tasks",
    capabilities=AgentCapabilities(
        streaming=False,
        push_notifications=False,
        state_transition_history=True,
    ),
    skills=[
        AgentSkill(
            id="expert_analysis",
            name="Expert Root-Cause Analysis",
            description="Deep expert-level root-cause analysis for complex, unresolved IT incidents.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["l3", "expert", "advanced"],
        ),
        AgentSkill(
            id="human_handoff_decision",
            name="Human Handoff Decision",
            description="Determine whether a human specialist must intervene and generate a handoff summary.",
            input_modes=["text"],
            output_modes=["text"],
            tags=["escalation", "handoff"],
        ),
    ],
    input_modes=["text"],
    output_modes=["text"],
    provider="AI Incident Management",
)

# ─────────────────────────────────────────────
# Registry
# ─────────────────────────────────────────────
AGENT_REGISTRY: dict[str, AgentCard] = {
    "l1_agent": L1_AGENT_CARD,
    "l2_agent": L2_AGENT_CARD,
    "l3_agent": L3_AGENT_CARD,
}
