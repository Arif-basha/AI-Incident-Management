"""
LangGraph workflow definition.
Builds the compiled graph with all nodes and edges.

Architecture (4-layer separation of concerns):
  ┌──────────────────────────────────────┐
  │             LangGraph                │  "What happens next?"
  │  Workflow orchestration, state,      │
  │  checkpointing, routing, HUMAN       │
  └─────────────────┬────────────────────┘
                    │
                    ▼
  ┌──────────────────────────────────────┐
  │                A2A                   │  "Which agent should act?"
  │  Agent-to-agent delegation via       │
  │  HTTP TaskRequest/TaskResponse       │
  └─────────────────┬────────────────────┘
                    │
                    ▼
  ┌──────────────────────────────────────┐
  │              CrewAI                  │  "How should I reason?"
  │  L1, L2, L3 reasoning crews          │
  └─────────────────┬────────────────────┘
                    │
                    ▼
  ┌──────────────────────────────────────┐
  │                MCP                   │  "Which capability do I need?"
  │  Tool-access layer (RAG, DB, etc.)   │
  └─────────────────┬────────────────────┘
             ┌──────┴───────┐
             ▼              ▼
          ChromaDB        SQLite

LangGraph decides routing (RESOLVED → final / ESCALATE → next level /
HUMAN_HANDOFF). A2A performs the actual agent delegation via HTTP.
CrewAI performs reasoning inside each agent. MCP provides tools.

The former LangGraph ToolNode + @tool layer has been REMOVED.
All operational tool calls now go through the MCP client:
    LangGraph node → MCPClient → MCP Server → tool handler → service/DB/RAG

The "tools" node and the conditional "tools" edge from diagnostics are gone.
Diagnostics node is a plain LLM call (no bind_tools, no tool_calls routing).
"""
import logging
from functools import lru_cache

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from backend.graph.state import IncidentState
from backend.graph.nodes import (
    rag_node,
    l1_resolution_node,
    diagnostics_node,
    routing_decision_node,
    l2_resolution_node,
    l3_resolution_node,
    human_handoff_node,
    generate_final_response_node,
    persist_incident_node,
)
from backend.graph.routing import (
    route_after_l1_verification,
    route_after_diagnostics,
    route_after_routing_decision,
    route_after_l2_verification,
    route_after_l3_verification,
)

logger = logging.getLogger(__name__)


def build_workflow():
    """Construct and compile the incident workflow graph."""
    workflow = StateGraph(IncidentState)

    # ── Nodes ──────────────────────────────────────────────
    # rag_node fetches RAG context via MCP (before A2A L1 delegation)
    workflow.add_node("rag", rag_node)
    # l1_resolution_node delegates to L1 Agent via A2A (POST /agents/l1_agent/tasks)
    workflow.add_node("l1_resolution", l1_resolution_node)
    workflow.add_node("diagnostics", diagnostics_node)
    # NOTE: "tools" ToolNode removed — operational tools accessed via MCP client
    workflow.add_node("routing_decision", routing_decision_node)
    # l2_resolution_node delegates to L2 Agent via A2A (POST /agents/l2_agent/tasks)
    workflow.add_node("l2_resolution", l2_resolution_node)
    # l3_resolution_node delegates to L3 Agent via A2A (POST /agents/l3_agent/tasks)
    workflow.add_node("l3_resolution", l3_resolution_node)
    workflow.add_node("human_handoff", human_handoff_node)
    workflow.add_node("generate_final_response", generate_final_response_node)
    workflow.add_node("persist_incident", persist_incident_node)

    # ── Entry Point ─────────────────────────────────────────
    workflow.set_entry_point("rag")

    # ── Deterministic Edges ─────────────────────────────────
    workflow.add_edge("rag", "l1_resolution")
    # Diagnostics always proceeds to routing_decision after a question is asked.
    # There is no longer a "tools" branch — MCP calls happen inside the node itself.
    workflow.add_edge("persist_incident", END)
    workflow.add_edge("generate_final_response", "persist_incident")
    workflow.add_edge("human_handoff", "persist_incident")

    # ── Conditional Edges ───────────────────────────────────
    # After L1: YES → final, NO → diagnostics, None → END (await user)
    workflow.add_conditional_edges(
        "l1_resolution",
        route_after_l1_verification,
        {
            "generate_final_response": "generate_final_response",
            "diagnostics": "diagnostics",
            "__end__": END,
        },
    )

    # After diagnostics: always routing_decision (no tools branch)
    workflow.add_conditional_edges(
        "diagnostics",
        route_after_diagnostics,
        {
            "diagnostics": "diagnostics",
            "l2_resolution": "l2_resolution",
            "__end__": END,
        },
    )

    # After routing decision: L2 | MORE_DIAGNOSTICS | HUMAN_HANDOFF
    # LangGraph decides escalation → A2A node performs the actual L2 delegation
    workflow.add_conditional_edges(
        "routing_decision",
        route_after_routing_decision,
        {
            "l2_resolution": "l2_resolution",
            "diagnostics": "diagnostics",
            "human_handoff": "human_handoff",
        },
    )

    # After L2: YES → final, NO → L3, None → END (await user)
    # LangGraph decides escalation → A2A node performs the actual L3 delegation
    workflow.add_conditional_edges(
        "l2_resolution",
        route_after_l2_verification,
        {
            "generate_final_response": "generate_final_response",
            "l3_resolution": "l3_resolution",
            "__end__": END,
        },
    )

    # After L3: YES → final, NO → human handoff, None → END (await user)
    workflow.add_conditional_edges(
        "l3_resolution",
        route_after_l3_verification,
        {
            "generate_final_response": "generate_final_response",
            "human_handoff": "human_handoff",
            "__end__": END,
        },
    )

    # ── Compile with MemorySaver (for within-session checkpoints) ──
    memory = MemorySaver()
    compiled = workflow.compile(checkpointer=memory)

    logger.info("LangGraph workflow compiled (A2A delegates to agents, MCP provides tools)")
    return compiled


@lru_cache(maxsize=1)
def get_workflow():
    """Return the cached compiled workflow."""
    return build_workflow()
