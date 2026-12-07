"""
MCP Router — exposes the MCP tool endpoints as a standard FastAPI APIRouter
mounted at the /mcp prefix on the main app (port 8000).

This is the recommended way to integrate the MCP server into the main app.
It avoids the ASGI sub-application prefix-stripping issue that causes
"Not Found" when visiting /mcp/* routes via app.mount().

Routes (all prefixed with /mcp):
  GET  /mcp/tools/list   — list all registered tools
  POST /mcp/tools/call   — call a named tool
  GET  /mcp/health       — MCP health check

The standalone MCP server (port 8001) is still available via:
  python run.py mcp-server
"""
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.mcp_server.tools import TOOL_REGISTRY, TOOL_DESCRIPTORS

logger = logging.getLogger(__name__)

mcp_router = APIRouter(prefix="/mcp", tags=["MCP Tools"])


# ── Schemas ──────────────────────────────────────────────────
class ToolCallRequest(BaseModel):
    name: str
    arguments: Dict[str, Any] = {}


class ToolCallResponse(BaseModel):
    name: str
    result: Dict[str, Any]
    error: Optional[str] = None


# ── Endpoints ────────────────────────────────────────────────
@mcp_router.get("/tools/list", summary="List all registered MCP tools")
def list_tools():
    """
    Return all tool descriptors including name, description, and inputSchema.

    Example: GET /mcp/tools/list
    """
    return {"tools": TOOL_DESCRIPTORS, "count": len(TOOL_DESCRIPTORS)}


@mcp_router.post(
    "/tools/call",
    response_model=ToolCallResponse,
    summary="Call a named MCP tool",
)
def call_tool(request: ToolCallRequest):
    """
    Dispatch a tool call by name.

    Example body:
      { "name": "search_knowledge_base", "arguments": { "query": "VPN issue" } }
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
        tool_error = result.pop("error", None) if isinstance(result, dict) else None
        return ToolCallResponse(name=request.name, result=result or {}, error=tool_error)
    except Exception as exc:
        logger.error("[MCP] Tool '%s' raised: %s", request.name, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Tool execution failed: {type(exc).__name__}",
        )


@mcp_router.get("/health", summary="MCP health check")
def mcp_health():
    """Quick health check for the MCP integration."""
    return {
        "status": "ok",
        "service": "MCP Router (integrated)",
        "tools": [t["name"] for t in TOOL_DESCRIPTORS],
        "count": len(TOOL_DESCRIPTORS),
    }
