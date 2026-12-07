"""
LangGraph node implementations.
L1 = basic steps → L2 = specialist (uses diagnostic answers) → L3 = expert

Architecture:
  - LangGraph handles: workflow orchestration, state, checkpointing, routing,
    human-in-the-loop pause/resume, final response generation, persistence.
  - A2A handles: agent-to-agent delegation (L1→L2, L2→L3) via HTTP TaskRequest/TaskResponse.
    Each LangGraph node sends a TaskRequest through the A2AClient to the
    corresponding agent's /agents/{agent_id}/tasks endpoint, which dispatches
    to the CrewAI crew.
  - CrewAI handles: reasoning inside each agent (L1 Crew, L2 Crew, L3 Crew).
  - MCP handles: all operational tool calls (RAG search, incident ops).
    Nodes call the MCPClient instead of using @tool / ToolNode.

MCP call chain for operational capabilities:
  LangGraph node → MCPClient.call_tool_sync() → MCP Server → tool handler
                                                          → RAG / SQLite

A2A call chain for agent delegation:
  LangGraph node → A2AClient.send_task_by_id_sync() → POST /agents/{agent_id}/tasks
                 → A2A Router → _dispatch_to_crew() → CrewAI crew → LLM
                                                                  → MCP (if needed)
"""
import json
import logging
import uuid
from typing import Any, Dict, List


from backend.graph.state import IncidentState
from backend.graph.prompts import (
    DIAGNOSTIC_SYSTEM_PROMPT, DIAGNOSTIC_USER_PROMPT,
    ROUTING_SYSTEM_PROMPT, ROUTING_USER_PROMPT,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# MCP client helper — single call site for all MCP tool calls from nodes
# ─────────────────────────────────────────────
def _call_mcp_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Call an MCP tool handler in-process via the shared TOOL_REGISTRY.

    The HTTP MCP endpoints (/mcp/tools/*) remain for external clients; calling our
    own server over HTTP from inside a request only added latency.
    """
    try:
        from backend.mcp_server.tools import TOOL_REGISTRY
        handler = TOOL_REGISTRY.get(tool_name)
        if handler is None:
            return {"error": "ToolNotFound", "detail": tool_name}
        logger.info("[MCP] Calling tool: %s", tool_name)
        return handler(arguments) or {}
    except Exception as exc:
        logger.error("[MCP] Tool call failed for '%s': %s", tool_name, exc)
        return {"error": str(type(exc).__name__), "detail": str(exc)}


# ─────────────────────────────────────────────
# A2A client helper — single call site for all A2A agent delegations from nodes
# ─────────────────────────────────────────────
def _send_a2a_task(
    agent_id: str,
    input_text: str,
    context: Dict[str, Any],
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Send an A2A TaskRequest to the specified agent and return the output dict.

    A2A call chain:
      node → _send_a2a_task() → A2AClient.send_task_by_id_sync()
           → POST /agents/{agent_id}/tasks → A2A Router → _dispatch_to_crew()
           → CrewAI crew → LLM (+ MCP tools if the crew needs them)

    Returns the agent's output dict (matching the LangGraph state schema for
    that level), or None if the A2A task failed.
    """
    from backend.a2a.client import A2AClient

    client = A2AClient()
    logger.info("[A2A] Delegating to agent '%s'", agent_id)

    try:
        response = client.send_task_by_id_sync(
            agent_id=agent_id,
            input=input_text,
            context=context,
            metadata=metadata,
        )
    except Exception as exc:
        logger.error("[A2A] send_task_by_id_sync raised for '%s': %s", agent_id, exc)
        return None

    if response.status == "completed":
        logger.info("[A2A] Agent '%s' completed task %s", agent_id, response.id)
        return response.output
    else:
        logger.error(
            "[A2A] Agent '%s' failed: status=%s error=%s",
            agent_id,
            response.status,
            response.error,
        )
        return None


# ─────────────────────────────────────────────
# LLM helper (for routing_decision — pure reasoning, no tools)
# ─────────────────────────────────────────────
def _get_llm(temperature: float = 0.3, tier: str = "smart"):
    from backend.llm import get_llm
    return get_llm(tier)


def _call_llm_json(system_prompt: str, user_prompt: str, tier: str = "smart") -> Dict[str, Any]:
    """Call the LLM for pure reasoning and parse a JSON object."""
    from backend.llm import call_json
    return call_json(system_prompt, user_prompt, tier=tier)


# ─────────────────────────────────────────────
# Formatting helpers (used by incident_service too)
# ─────────────────────────────────────────────
def _format_diagnostic_qa(questions: List[Dict], answers: List[Dict]) -> str:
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


def _format_l3_summary(l3: Dict) -> str:
    if not l3:
        return "No L3 resolution attempted."
    actions = "\n".join(f"  - {a}" for a in l3.get("recommended_actions", []))
    return f"Expert root cause: {l3.get('root_cause', 'N/A')}\nActions tried:\n{actions}"


def _steps_text(steps: List[str], limit: int = 4) -> str:
    """Concise numbered list; strips any 'Step N:' prefix the LLM adds."""
    import re
    cleaned = []
    for st in (steps or [])[:limit]:
        st = re.sub(r"^\s*(step|action)\s*\d+\s*[:.\-)]\s*", "", str(st), flags=re.I).strip()
        if st:
            cleaned.append(st)
    return "\n".join(f"{i+1}. {st}" for i, st in enumerate(cleaned))


# ─────────────────────────────────────────────
# Node: RAG retrieval — via MCP search_knowledge_base tool
#
# MCP call chain:
#   rag_node → _call_mcp_tool("search_knowledge_base") → MCPClient
#           → POST /mcp/tools/call → tools.py:search_knowledge_base()
#           → retriever.retrieve_documents() → ChromaDB
# ─────────────────────────────────────────────
def rag_node(state: IncidentState) -> Dict[str, Any]:
    """
    Retrieve relevant ITSM knowledge by calling the MCP search_knowledge_base tool.

    This runs BEFORE the A2A L1 delegation so that the RAG context is available
    in the state and can be passed to L1 via the TaskRequest context.
    """
    query = state["query"]
    logger.info("[RAG] Retrieving via MCP for: %.60s", query)

    mcp_result = _call_mcp_tool("search_knowledge_base", {"query": query, "k": 4})

    if mcp_result.get("error"):
        logger.warning("[RAG] MCP search_knowledge_base returned error: %s — degrading gracefully",
                       mcp_result["error"])
        doc_list = []
        context = "Knowledge base temporarily unavailable."
    else:
        raw_results = mcp_result.get("results", [])
        doc_list = [
            {
                "content": r.get("content", ""),
                "source": r.get("source", ""),
                "ci_subcat": r.get("ci_subcat", ""),
            }
            for r in raw_results
        ]
        context = mcp_result.get("context", "No relevant documents found.")
        logger.info("[RAG] MCP returned %d documents", len(doc_list))

    return {
        "retrieved_documents": doc_list,
        "context": context,
        "current_node": "rag",
        "conversation_history": [{"role": "system", "content": f"Retrieved {len(doc_list)} relevant records."}],
    }


# ─────────────────────────────────────────────
# Node: L1 Resolution — via A2A delegation to L1 Agent
#
# A2A call chain:
#   l1_resolution_node → _send_a2a_task("l1_agent") → A2AClient
#                     → POST /agents/l1_agent/tasks
#                     → A2A Router → _dispatch_to_crew("l1_agent")
#                     → CrewAI L1 Crew → LLM
#
# The L1 crew receives RAG context (fetched by rag_node via MCP) in the
# TaskRequest context. L1 does NOT directly access ChromaDB or SQLite —
# it goes through MCP only if its CrewAI reasoning needs a tool.
# ─────────────────────────────────────────────
def l1_resolution_node(state: IncidentState) -> Dict[str, Any]:
    """
    Generate basic first-response troubleshooting steps by delegating to the
    L1 Agent through A2A.

    A2A call chain:
      l1_resolution_node → A2AClient.send_task_by_id_sync("l1_agent")
                        → POST /agents/l1_agent/tasks
                        → _dispatch_to_crew → run_l1_crew() → CrewAI Agent+Task → LLM
    """
    logger.info("[A2A] LangGraph → L1: Delegating to L1 Agent via A2A")

    task_input = state["query"]
    task_context = {
        "query": state["query"],
        "context": state.get("context", ""),
        "retrieved_documents": state.get("retrieved_documents", []),
        "incident_id": state.get("incident_id", ""),
        "thread_id": state.get("thread_id", ""),
        "user_id": state.get("user_id", 0),
    }
    task_metadata = {
        "source_agent": "langgraph",
        "resolution_level": "L1",
        "delegation_count": 0,
    }

    result = _send_a2a_task("l1_agent", task_input, task_context, task_metadata)

    if result is None:
        # A2A failed — use L1 fallback
        logger.error("[A2A] L1 delegation failed — using fallback")
        result = {
            "root_cause_hypothesis": "Unable to determine root cause — A2A delegation failed",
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

    display = (
        f"**Try these steps:**\n\n{_steps_text(result.get('resolution_steps', []))}\n\n"
        f"**Did this resolve your issue?**"
    )

    return {
        "l1_resolution": result,
        "current_node": "l1_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "user_resolved": None,
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Diagnostics — plain LLM reasoning (no bind_tools / ToolNode)
#
# The diagnostics node now uses a plain LLM call to generate one targeted
# question. If additional context is needed, the node calls MCP directly
# via _call_mcp_tool() before invoking the LLM.
# ─────────────────────────────────────────────
def _fallback_questions(query: str, count: int) -> List[str]:
    """Only used if the LLM fails; still references the incident text."""
    topic = (query or "this issue").strip().rstrip(".?!")
    topic = topic if len(topic) <= 60 else topic[:57] + "..."
    base = [
        f"What exact error message or behaviour do you see with \"{topic}\"?",
        "When did it start, and did anything change just before (update, move, new device)?",
        "Does it happen on every device or account, or only one?",
        "Does it happen every time or intermittently, and on which network/location?",
        "What have you tried yourself besides the steps above?",
    ]
    return base[:count]


def _generate_questions(state: IncidentState, count: int) -> List[str]:
    """ONE LLM call -> `count` questions tailored to this incident."""
    try:
        result = _call_llm_json(
            DIAGNOSTIC_SYSTEM_PROMPT.format(count=count),
            DIAGNOSTIC_USER_PROMPT.format(
                query=state["query"],
                context=(state.get("context") or "None")[:1500],
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                count=count,
            ),
            tier="fast",
        )
        seen, uniq = set(), []
        for q in result.get("questions", []):
            q = str(q).strip()
            if q and q.lower() not in seen:
                seen.add(q.lower())
                uniq.append(q)
        if len(uniq) < count:
            uniq += [q for q in _fallback_questions(state["query"], count) if q.lower() not in seen]
        return uniq[:count]
    except Exception as exc:
        logger.error("[DIAGNOSTICS] question generation failed: %s", exc)
        return _fallback_questions(state["query"], count)


def diagnostics_node(state: IncidentState) -> Dict[str, Any]:
    """
    Ask diagnostic questions one by one.

    The first visit makes ONE LLM call that writes all questions tailored to the
    incident. Later visits show the next stored question (no LLM call).
    """
    total = state.get("max_diagnostic_rounds", 5)
    diagnostic_round = state.get("diagnostic_round", 0) + 1
    questions = list(state.get("diagnostic_questions", []))
    planned = list(state.get("planned_questions", []))

    if len(planned) < total:
        generated = _generate_questions(state, total)
        planned += [q for q in generated if q not in planned][: total - len(planned)]

    question_text = planned[diagnostic_round - 1] if diagnostic_round - 1 < len(planned) else \
        "Is there anything else relevant about the issue?"
    q_id = f"diag_{diagnostic_round}"
    questions.append({"question_id": q_id, "question": question_text, "answer": None})

    display = f"**Question {diagnostic_round} of {total}:** {question_text}"
    return {
        "diagnostic_questions": questions,
        "planned_questions": planned,
        "diagnostic_questions_text": question_text,
        "diagnostic_round": diagnostic_round,
        "asked_questions": list(state.get("asked_questions", [])) + [q_id],
        "current_node": "diagnostics",
        "awaiting_user_input": True,
        "user_input_type": "diagnostic",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Routing decision — pure LLM reasoning
# ─────────────────────────────────────────────
def routing_decision_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[ROUTING] Deciding next step")
    current_round = state.get("diagnostic_round", 0)
    max_rounds = state.get("max_diagnostic_rounds", 3)

    try:
        result = _call_llm_json(
            ROUTING_SYSTEM_PROMPT.format(max_rounds=max_rounds),
            ROUTING_USER_PROMPT.format(
                query=state["query"],
                l1_summary=_format_l1_summary(state.get("l1_resolution", {})),
                diagnostic_qa=_format_diagnostic_qa(
                    state.get("diagnostic_questions", []),
                    state.get("diagnostic_answers", []),
                ),
                current_round=current_round,
                max_rounds=max_rounds,
            ),
        )
    except Exception as exc:
        logger.error("[ROUTING] LLM failed: %s", exc)
        result = {
            "routing_decision": "L2",
            "confidence": 0.5,
            "reason": "Routing error — defaulting to L2",
            "missing_information": [],
        }

    return {
        "routing_decision": result.get("routing_decision", "L2"),
        "routing_confidence": float(result.get("confidence", 0.5)),
        "routing_reason": result.get("reason", ""),
        "missing_information": result.get("missing_information", []),
        "current_node": "routing_decision",
        "awaiting_user_input": False,
        "user_input_type": "none",
    }


# ─────────────────────────────────────────────
# Node: L2 Resolution — via A2A delegation to L2 Agent
#
# A2A call chain:
#   l2_resolution_node → _send_a2a_task("l2_agent") → A2AClient
#                     → POST /agents/l2_agent/tasks
#                     → A2A Router → _dispatch_to_crew("l2_agent")
#                     → CrewAI L2 Crew → LLM
#
# L2 receives the full incident context: original query, RAG context,
# L1 analysis, diagnostic Q&A, and routing reason. This is propagated via
# the TaskRequest context.
# ─────────────────────────────────────────────
def l2_resolution_node(state: IncidentState) -> Dict[str, Any]:
    """
    Generate specialist analysis by delegating to the L2 Agent through A2A.

    A2A call chain:
      l2_resolution_node → A2AClient.send_task_by_id_sync("l2_agent")
                        → POST /agents/l2_agent/tasks
                        → _dispatch_to_crew → run_l2_crew() → CrewAI Agent+Task → LLM
    """
    logger.info("[A2A] L1 → L2: Delegating to L2 Agent via A2A")

    task_input = (
        f"I cannot resolve this incident. Please perform a specialist Level 2 "
        f"root-cause analysis.\n\n"
        f"Original incident: {state['query']}"
    )
    task_context = {
        "query": state["query"],
        "context": state.get("context", ""),
        "retrieved_documents": state.get("retrieved_documents", []),
        "incident_id": state.get("incident_id", ""),
        "thread_id": state.get("thread_id", ""),
        "user_id": state.get("user_id", 0),
        "l1_resolution": state.get("l1_resolution", {}),
        "diagnostic_questions": state.get("diagnostic_questions", []),
        "diagnostic_answers": state.get("diagnostic_answers", []),
        "routing_reason": state.get("routing_reason", ""),
        "routing_decision": state.get("routing_decision", ""),
    }
    task_metadata = {
        "source_agent": "l1_agent",
        "target_agent": "l2_agent",
        "resolution_level": "L1",
        "delegation_count": 1,
    }

    result = _send_a2a_task("l2_agent", task_input, task_context, task_metadata)

    if result is None:
        # A2A failed — use L2 fallback
        logger.error("[A2A] L2 delegation failed — using fallback")
        result = {
            "root_cause_analysis": "Unable to generate L2 analysis — A2A delegation failed",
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

    display = (
        f"**Try these steps:**\n\n{_steps_text(result.get('resolution_steps', []))}\n\n"
        f"**Did this resolve your issue?**"
    )

    return {
        "l2_analysis": result,
        "l2_resolved": None,
        "current_node": "l2_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: L3 Resolution — via A2A delegation to L3 Agent
#
# A2A call chain:
#   l3_resolution_node → _send_a2a_task("l3_agent") → A2AClient
#                     → POST /agents/l3_agent/tasks
#                     → A2A Router → _dispatch_to_crew("l3_agent")
#                     → CrewAI L3 Crew → LLM
#
# L3 receives the complete accumulated context: original query, RAG context,
# L1 analysis, L2 analysis, diagnostic Q&A — everything needed for expert analysis.
# ─────────────────────────────────────────────
def l3_resolution_node(state: IncidentState) -> Dict[str, Any]:
    """
    Generate expert analysis by delegating to the L3 Agent through A2A.

    A2A call chain:
      l3_resolution_node → A2AClient.send_task_by_id_sync("l3_agent")
                        → POST /agents/l3_agent/tasks
                        → _dispatch_to_crew → run_l3_crew() → CrewAI Agent+Task → LLM
    """
    logger.info("[A2A] L2 → L3: Delegating to L3 Agent via A2A")

    task_input = (
        f"Escalating to Level 3 expert support. Both L1 and L2 could not resolve this.\n"
        f"Please perform deep expert-level root-cause analysis."
    )
    task_context = {
        "query": state["query"],
        "context": state.get("context", ""),
        "retrieved_documents": state.get("retrieved_documents", []),
        "incident_id": state.get("incident_id", ""),
        "thread_id": state.get("thread_id", ""),
        "user_id": state.get("user_id", 0),
        "l1_resolution": state.get("l1_resolution", {}),
        "diagnostic_questions": state.get("diagnostic_questions", []),
        "diagnostic_answers": state.get("diagnostic_answers", []),
        "l2_analysis": state.get("l2_analysis", {}),
        "routing_reason": state.get("routing_reason", ""),
    }
    task_metadata = {
        "source_agent": "l2_agent",
        "target_agent": "l3_agent",
        "resolution_level": "L2",
        "delegation_count": 2,
    }

    result = _send_a2a_task("l3_agent", task_input, task_context, task_metadata)

    if result is None:
        # A2A failed — use L3 fallback
        logger.error("[A2A] L3 delegation failed — using fallback")
        result = {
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

    display = (
        f"**Try these steps:**\n\n{_steps_text(result.get('recommended_actions', []))}\n\n"
        f"**Did this resolve your issue?**"
    )

    return {
        "l3_analysis": result,
        "l3_resolved": None,
        "current_node": "l3_resolution",
        "awaiting_user_input": True,
        "user_input_type": "verification",
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Human Handoff
# ─────────────────────────────────────────────
def human_handoff_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[HUMAN HANDOFF] Escalating incident: %s", state.get("incident_id"))

    l3 = state.get("l3_analysis", {})
    reason = (
        l3.get("human_handoff_reason", "")
        or state.get("routing_reason", "")
        or "Issue could not be resolved at L1, L2, or L3. Requires human specialist intervention."
    )
    ai_confidence = float(l3.get("confidence", state.get("routing_confidence", 0.2)))

    diagnostic_qa = _format_diagnostic_qa(
        state.get("diagnostic_questions", []),
        state.get("diagnostic_answers", []),
    )

    summary_parts = [
        f"**INCIDENT ESCALATED TO HUMAN SUPPORT**\n",
        f"**Issue:** {state.get('query', '')}",
        f"\n**L1 Steps Tried:**\n{_format_l1_summary(state.get('l1_resolution', {}))}",
    ]
    if diagnostic_qa and diagnostic_qa != "No diagnostic questions asked yet.":
        summary_parts.append(f"\n**Diagnostic Information Collected:**\n{diagnostic_qa}")
    if state.get("l2_analysis"):
        summary_parts.append(f"\n**L2 Steps Tried:**\n{_format_l2_summary(state.get('l2_analysis', {}))}")
    if state.get("l3_analysis"):
        summary_parts.append(f"\n**L3 Steps Tried:**\n{_format_l3_summary(state.get('l3_analysis', {}))}")
    summary_parts.append(f"\n**Escalation Reason:** {reason}")

    display = (
        f"**Escalated to human support.** A specialist will contact you shortly.\n\n"
        f"Incident ID: `{state.get('incident_id', 'N/A')}`"
    )

    return {
        "human_handoff": True,
        "human_handoff_reason": reason,
        "status": "ESCALATED",
        "resolution_level": "HUMAN_HANDOFF",
        "current_node": "human_handoff",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "final_response": display,
        "conversation_history": [{"role": "assistant", "content": display}],
    }


# ─────────────────────────────────────────────
# Node: Final response (resolved)
# ─────────────────────────────────────────────
def generate_final_response_node(state: IncidentState) -> Dict[str, Any]:
    logger.info("[FINAL] Generating success response")

    if state.get("l3_resolved"):
        level = "L3"
    elif state.get("l2_resolved"):
        level = "L2"
    else:
        level = "L1"

    final = f"**Resolved.** Incident `{state.get('incident_id', 'N/A')}` closed ({level})."

    return {
        "final_response": final,
        "status": "RESOLVED",
        "resolution_level": level,
        "current_node": "final_response",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "conversation_history": [{"role": "assistant", "content": final}],
    }


# ─────────────────────────────────────────────
# Node: Persist incident to DB
# ─────────────────────────────────────────────
def persist_incident_node(state: IncidentState) -> Dict[str, Any]:
    """Persistence happens once in the service layer after each run; no duplicate DB writes here."""
    return {"current_node": "persisted"}
