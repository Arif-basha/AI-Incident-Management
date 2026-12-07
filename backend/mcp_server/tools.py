"""
MCP Tool handlers — five domain tools exposed over the Model Context Protocol.

Each handler receives a typed dict of arguments and returns a plain dict result.
These are called by the MCP server's POST /tools/call dispatcher.
"""
import json
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Tool: search_knowledge_base
# ─────────────────────────────────────────────
def search_knowledge_base(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform a semantic similarity search against the ChromaDB ITSM knowledge base.

    Arguments:
        query (str): The search query text.
        k (int, optional): Number of results to return. Default 5.
    """
    query = arguments.get("query", "")
    k = int(arguments.get("k", 5))

    if not query:
        return {"error": "query argument is required", "results": []}

    try:
        from backend.rag.retriever import retrieve_documents, format_context
        docs = retrieve_documents(query, k=k)
        results = [
            {
                "content": d.page_content,
                "source": d.metadata.get("source", ""),
                "ci_subcat": d.metadata.get("ci_subcat", ""),
            }
            for d in docs
        ]
        context = format_context(docs)
        logger.info("[MCP] search_knowledge_base: %d results for '%s'", len(results), query[:60])
        return {"results": results, "context": context, "count": len(results)}
    except Exception as exc:
        logger.error("[MCP] search_knowledge_base failed: %s", exc)
        return {"error": str(type(exc).__name__), "results": [], "count": 0}


# ─────────────────────────────────────────────
# Tool: create_incident
# ─────────────────────────────────────────────
def create_incident(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a new incident record in the database.

    Arguments:
        user_id (int): The user's database ID.
        query (str): The user's incident description.
        incident_id (str): UUID for the new incident.
        thread_id (str): LangGraph thread UUID.
    """
    user_id = arguments.get("user_id")
    query = arguments.get("query", "")
    incident_id = arguments.get("incident_id", "")
    thread_id = arguments.get("thread_id", "")

    if not all([user_id, query, incident_id, thread_id]):
        return {"error": "user_id, query, incident_id and thread_id are all required"}

    try:
        from backend.database.connection import SessionLocal
        from backend.database.models import Incident

        db = SessionLocal()
        try:
            incident = Incident(
                incident_id=incident_id,
                thread_id=thread_id,
                user_id=int(user_id),
                user_query=query,
                status="IN_PROGRESS",
            )
            db.add(incident)
            db.commit()
            db.refresh(incident)
            logger.info("[MCP] create_incident: created %s", incident_id)
            return {
                "incident_id": incident_id,
                "thread_id": thread_id,
                "status": incident.status,
                "created": True,
            }
        finally:
            db.close()
    except Exception as exc:
        logger.error("[MCP] create_incident failed: %s", exc)
        return {"error": str(type(exc).__name__), "created": False}


# ─────────────────────────────────────────────
# Tool: get_incident_status
# ─────────────────────────────────────────────
def get_incident_status(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fetch the current status and metadata of an incident.

    Arguments:
        incident_id (str): The UUID of the incident.
    """
    incident_id = arguments.get("incident_id", "")
    if not incident_id:
        return {"error": "incident_id is required"}

    try:
        from backend.database.connection import SessionLocal
        from backend.database.repository import get_incident_by_id

        db = SessionLocal()
        try:
            incident = get_incident_by_id(db, incident_id)
            if not incident:
                return {"error": "Incident not found", "incident_id": incident_id}
            return {
                "incident_id": incident_id,
                "status": incident.status,
                "resolution_level": incident.resolution_level or "",
                "human_handoff": bool(incident.human_handoff),
                "routing_decision": incident.routing_decision or "",
                "diagnostic_round": len(incident.diagnostic_questions or []),
                "created_at": incident.created_at.isoformat() if incident.created_at else "",
                "updated_at": incident.updated_at.isoformat() if incident.updated_at else "",
            }
        finally:
            db.close()
    except Exception as exc:
        logger.error("[MCP] get_incident_status failed: %s", exc)
        return {"error": str(type(exc).__name__)}


# ─────────────────────────────────────────────
# Tool: escalate_incident
# ─────────────────────────────────────────────
def escalate_incident(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mark an incident as ESCALATED with the given reason.

    Arguments:
        incident_id (str): The UUID of the incident.
        reason (str): The escalation reason.
    """
    incident_id = arguments.get("incident_id", "")
    reason = arguments.get("reason", "Escalated via MCP tool")

    if not incident_id:
        return {"error": "incident_id is required"}

    try:
        from backend.database.connection import SessionLocal
        from backend.database.repository import get_incident_by_id, update_incident

        db = SessionLocal()
        try:
            incident = get_incident_by_id(db, incident_id)
            if not incident:
                return {"error": "Incident not found", "incident_id": incident_id}
            update_incident(
                db,
                incident_id,
                status="ESCALATED",
                human_handoff=True,
                human_handoff_reason=reason,
                resolution_level="HUMAN_HANDOFF",
            )
            logger.info("[MCP] escalate_incident: escalated %s", incident_id)
            return {"incident_id": incident_id, "escalated": True, "reason": reason}
        finally:
            db.close()
    except Exception as exc:
        logger.error("[MCP] escalate_incident failed: %s", exc)
        return {"error": str(type(exc).__name__), "escalated": False}


# ─────────────────────────────────────────────
# Tool: list_handoffs
# ─────────────────────────────────────────────
def list_handoffs(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return the list of pending (unresolved) human handoffs.

    Arguments:
        limit (int, optional): Maximum handoffs to return. Default 20.
        resolved (bool, optional): Filter by resolved status. Default False (pending only).
    """
    limit = int(arguments.get("limit", 20))
    resolved = arguments.get("resolved", False)
    if isinstance(resolved, str):
        resolved = resolved.lower() in ("true", "1", "yes")

    try:
        from backend.database.connection import SessionLocal
        from backend.database.repository import get_handoffs

        db = SessionLocal()
        try:
            handoffs = get_handoffs(db, limit=limit, resolved=resolved)
            results = [
                {
                    "handoff_id": h.id,
                    "incident_id": h.incident.incident_id if h.incident else None,
                    "issue_summary": h.issue_summary or "",
                    "escalation_reason": h.escalation_reason or "",
                    "ai_confidence": h.ai_confidence,
                    "resolved": bool(h.resolved_by_agent),
                    "created_at": h.created_at.isoformat() if h.created_at else "",
                }
                for h in handoffs
            ]
            logger.info("[MCP] list_handoffs: %d handoffs returned", len(results))
            return {"handoffs": results, "count": len(results)}
        finally:
            db.close()
    except Exception as exc:
        logger.error("[MCP] list_handoffs failed: %s", exc)
        return {"error": str(type(exc).__name__), "handoffs": [], "count": 0}


# ─────────────────────────────────────────────
# Tool registry
# ─────────────────────────────────────────────
TOOL_REGISTRY: Dict[str, Any] = {
    "search_knowledge_base": search_knowledge_base,
    "create_incident": create_incident,
    "get_incident_status": get_incident_status,
    "escalate_incident": escalate_incident,
    "list_handoffs": list_handoffs,
}

TOOL_DESCRIPTORS = [
    {
        "name": "search_knowledge_base",
        "description": (
            "Perform a semantic search against the ITSM knowledge base (46k+ historical incidents). "
            "Returns the top-k most relevant documents and a formatted context string."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The incident or search query text."},
                "k": {"type": "integer", "description": "Number of results to return (default 5)."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_incident",
        "description": "Create a new incident record in the database.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "integer", "description": "The user's database ID."},
                "query": {"type": "string", "description": "The user's incident description."},
                "incident_id": {"type": "string", "description": "UUID for the new incident."},
                "thread_id": {"type": "string", "description": "LangGraph thread UUID."},
            },
            "required": ["user_id", "query", "incident_id", "thread_id"],
        },
    },
    {
        "name": "get_incident_status",
        "description": "Fetch the current status, resolution level, and metadata of an incident.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "incident_id": {"type": "string", "description": "The UUID of the incident."},
            },
            "required": ["incident_id"],
        },
    },
    {
        "name": "escalate_incident",
        "description": "Mark an incident as ESCALATED to human support with the given reason.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "incident_id": {"type": "string", "description": "The UUID of the incident."},
                "reason": {"type": "string", "description": "The escalation reason."},
            },
            "required": ["incident_id"],
        },
    },
    {
        "name": "list_handoffs",
        "description": "Return a list of pending (or resolved) human handoff records.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Maximum number of records to return (default 20)."},
                "resolved": {"type": "boolean", "description": "If true, return resolved handoffs; otherwise pending."},
            },
        },
    },
]
