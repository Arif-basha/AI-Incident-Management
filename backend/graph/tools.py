"""
MCP Tool Registry — reference module.

All operational tool execution in this application goes through the MCP server.
LangGraph nodes call tools via MCPClient.call_tool_sync(); they do NOT use
LangChain @tool decorators or LangGraph ToolNode.

Architecture:
  LangGraph node → MCPClient.call_tool_sync()
      → POST /mcp/tools/call
          → MCP Server (backend/mcp_server/tools.py)
              → service / repository / RAG

Registered MCP tools
─────────────────────
Each entry documents the tool name, required arguments, and return shape.
These are the canonical definitions — the MCP server enforces them.
"""

# ── Tool: search_knowledge_base ───────────────────────────────────────────────
# Searches the ITSM ChromaDB knowledge base for documents relevant to a query.
#
# Arguments:
#   query : str   — search text (incident description or keyword)
#   k     : int   — number of results to return  (default 5)
#
# Returns:
#   {
#     "results": [{"content": str, "source": str, "ci_subcat": str}, ...],
#     "context": str,       # pre-formatted text block for LLM prompts
#     "total": int
#   }
SEARCH_KNOWLEDGE_BASE = "search_knowledge_base"

# ── Tool: create_incident ─────────────────────────────────────────────────────
# Creates a new incident record in the database.
#
# Arguments:
#   user_id     : int
#   query       : str
#   thread_id   : str  (optional)
#
# Returns:
#   {"incident_id": str, "status": str, "created_at": str}
CREATE_INCIDENT = "create_incident"

# ── Tool: get_incident_status ─────────────────────────────────────────────────
# Fetches the current status of an incident from the database.
#
# Arguments:
#   incident_id : str
#
# Returns:
#   {
#     "incident_id": str, "status": str,
#     "resolution_level": str, "routing_decision": str,
#     "human_handoff": bool, "diagnostic_rounds": int
#   }
GET_INCIDENT_STATUS = "get_incident_status"

# ── Tool: escalate_incident ───────────────────────────────────────────────────
# Marks an incident as ESCALATED and records the reason.
#
# Arguments:
#   incident_id : str
#   reason      : str
#
# Returns:
#   {"success": bool, "message": str}
ESCALATE_INCIDENT = "escalate_incident"

# ── Tool: list_handoffs ───────────────────────────────────────────────────────
# Returns all open human-handoff records (unassigned escalations).
#
# Arguments:  (none)
#
# Returns:
#   {"handoffs": [{"id": int, "incident_id": str, "issue_summary": str, ...}]}
LIST_HANDOFFS = "list_handoffs"


# Ordered registry used by tests and documentation tooling.
MCP_TOOLS = [
    SEARCH_KNOWLEDGE_BASE,
    CREATE_INCIDENT,
    GET_INCIDENT_STATUS,
    ESCALATE_INCIDENT,
    LIST_HANDOFFS,
]
