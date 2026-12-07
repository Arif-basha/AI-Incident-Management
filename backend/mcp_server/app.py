"""
MCP Server — standalone FastAPI application (port 8001).

Implements the Model Context Protocol over HTTP:
  GET  /tools/list   → list all available tools with their JSON schemas
  POST /tools/call   → call a named tool with arguments

Also mountable as a sub-application on the main FastAPI app at prefix /mcp.
Binds to 127.0.0.1 only (never 0.0.0.0).
"""
import logging
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import Any, Dict, Optional

# Ensure project root is on sys.path when run standalone
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from backend.mcp_server.tools import TOOL_REGISTRY, TOOL_DESCRIPTORS  # noqa: E402

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# FastAPI app (can be used standalone or mounted)
# ─────────────────────────────────────────────
mcp_app = FastAPI(
    title="AI Incident Management — MCP Server",
    version="1.0.0",
    description=(
        "Model Context Protocol server exposing incident-domain tools: "
        "search_knowledge_base, create_incident, get_incident_status, "
        "escalate_incident, list_handoffs."
    ),
)


# ─────────────────────────────────────────────
# Request / Response schemas
# ─────────────────────────────────────────────
class ToolCallRequest(BaseModel):
    name: str
    arguments: Dict[str, Any] = {}


class ToolCallResponse(BaseModel):
    name: str
    result: Dict[str, Any]
    error: Optional[str] = None


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────
@mcp_app.get("/tools/list", summary="List all registered MCP tools")
def list_tools():
    """Return all tool descriptors including name, description, and inputSchema."""
    return {"tools": TOOL_DESCRIPTORS, "count": len(TOOL_DESCRIPTORS)}


@mcp_app.post(
    "/tools/call",
    response_model=ToolCallResponse,
    summary="Call a named MCP tool",
)
def call_tool(request: ToolCallRequest):
    """
    Dispatch a tool call by name.

    Body:
      {
        "name": "search_knowledge_base",
        "arguments": { "query": "VPN connection issue", "k": 5 }
      }
    """
    handler = TOOL_REGISTRY.get(request.name)
    if handler is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tool '{request.name}' not found. Available: {list(TOOL_REGISTRY.keys())}",
        )

    logger.info("[MCP] Calling tool '%s' with args: %s", request.name, request.arguments)
    try:
        result = handler(request.arguments)
        # Surface errors returned by tool handlers as a non-exception response
        tool_error = result.pop("error", None) if isinstance(result, dict) else None
        return ToolCallResponse(name=request.name, result=result or {}, error=tool_error)
    except Exception as exc:
        logger.error("[MCP] Tool '%s' raised: %s", request.name, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Tool execution failed: {type(exc).__name__}",
        )


@mcp_app.get("/health", summary="MCP server health check")
def mcp_health():
    return {
        "status": "ok",
        "service": "MCP Server",
        "tools": [t["name"] for t in TOOL_DESCRIPTORS],
    }


# ─────────────────────────────────────────────
# Standalone entry point
# ─────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    uvicorn.run(
        "backend.mcp_server.app:mcp_app",
        host="127.0.0.1",
        port=8001,
        reload=False,
    )
