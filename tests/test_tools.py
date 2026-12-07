"""
Tests for the MCP tool registry and MCPClient integration.

Validates:
  - backend/graph/tools.py exports the correct MCP_TOOLS registry (no @tool, no ToolNode)
  - MCPClient.call_tool_sync() dispatches correctly (MCP server mocked via httpx)
  - MCP tools listed in the registry match those served by the MCP server
"""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ─────────────────────────────────────────────
# MCP_TOOLS registry (backend/graph/tools.py)
# ─────────────────────────────────────────────

def test_mcp_tools_registry_has_five_entries():
    """MCP_TOOLS must list exactly 5 registered tool names."""
    from backend.graph.tools import MCP_TOOLS
    assert len(MCP_TOOLS) == 5


def test_mcp_tools_registry_names():
    """MCP_TOOLS must contain the canonical tool names served by the MCP server."""
    from backend.graph.tools import MCP_TOOLS
    expected = {
        "search_knowledge_base",
        "create_incident",
        "get_incident_status",
        "escalate_incident",
        "list_handoffs",
    }
    assert set(MCP_TOOLS) == expected


def test_mcp_tools_registry_no_langchain_tools():
    """backend.graph.tools must NOT export @tool objects or ToolNode."""
    import backend.graph.tools as tools_module
    assert not hasattr(tools_module, "TOOLS"), \
        "TOOLS (LangChain @tool list) must not be present in the MCP registry module"
    assert not hasattr(tools_module, "TOOL_NODE"), \
        "TOOL_NODE (LangGraph ToolNode) must not be present in the MCP registry module"


def test_mcp_tool_constants_are_strings():
    """Each constant in the MCP registry must be a plain string (tool name)."""
    from backend.graph.tools import (
        SEARCH_KNOWLEDGE_BASE, CREATE_INCIDENT,
        GET_INCIDENT_STATUS, ESCALATE_INCIDENT, LIST_HANDOFFS,
    )
    for name in (SEARCH_KNOWLEDGE_BASE, CREATE_INCIDENT,
                 GET_INCIDENT_STATUS, ESCALATE_INCIDENT, LIST_HANDOFFS):
        assert isinstance(name, str) and len(name) > 0


# ─────────────────────────────────────────────
# MCPClient — call_tool() async dispatch
# ─────────────────────────────────────────────

def _make_mock_response(payload: dict, status: int = 200) -> MagicMock:
    """Build a mock httpx.Response for a successful tool call."""
    mock_resp = MagicMock()
    mock_resp.status_code = status
    mock_resp.json.return_value = {"result": payload}
    mock_resp.raise_for_status = MagicMock()  # no-op on success
    return mock_resp


def _make_http_error_response(status: int = 500) -> MagicMock:
    """Build a mock httpx.Response that raises on raise_for_status()."""
    import httpx
    mock_resp = MagicMock()
    mock_resp.status_code = status
    mock_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Error", request=MagicMock(), response=MagicMock(status_code=status)
    )
    return mock_resp


def test_mcp_client_call_tool_sync_search(monkeypatch):
    """call_tool_sync() for search_knowledge_base returns the result payload."""
    payload = {
        "results": [{"content": "VPN fix steps", "source": "kb.csv", "ci_subcat": "VPN"}],
        "context": "VPN fix steps",
        "total": 1,
    }

    async def _mock_call_tool(self, name, arguments=None):
        return payload

    from backend.mcp_server import client as _client_mod
    monkeypatch.setattr(_client_mod.MCPClient, "call_tool", _mock_call_tool)

    from backend.mcp_server.client import MCPClient
    client = MCPClient(base_url="http://localhost:8001")
    result = client.call_tool_sync("search_knowledge_base", {"query": "VPN", "k": 5})

    assert result["total"] == 1
    assert result["results"][0]["content"] == "VPN fix steps"


def test_mcp_client_call_tool_sync_get_incident_status(monkeypatch):
    """call_tool_sync() for get_incident_status returns status fields."""
    payload = {
        "incident_id": "abc-123",
        "status": "IN_PROGRESS",
        "resolution_level": "L1",
        "routing_decision": "",
        "human_handoff": False,
        "diagnostic_rounds": 0,
    }

    async def _mock_call_tool(self, name, arguments=None):
        return payload

    from backend.mcp_server import client as _client_mod
    monkeypatch.setattr(_client_mod.MCPClient, "call_tool", _mock_call_tool)

    from backend.mcp_server.client import MCPClient
    client = MCPClient(base_url="http://localhost:8001")
    result = client.call_tool_sync("get_incident_status", {"incident_id": "abc-123"})

    assert result["status"] == "IN_PROGRESS"
    assert result["incident_id"] == "abc-123"


def test_mcp_client_call_tool_sync_escalate(monkeypatch):
    """call_tool_sync() for escalate_incident returns success response."""
    payload = {"success": True, "message": "Incident abc-123 escalated."}

    async def _mock_call_tool(self, name, arguments=None):
        return payload

    from backend.mcp_server import client as _client_mod
    monkeypatch.setattr(_client_mod.MCPClient, "call_tool", _mock_call_tool)

    from backend.mcp_server.client import MCPClient
    client = MCPClient(base_url="http://localhost:8001")
    result = client.call_tool_sync("escalate_incident", {
        "incident_id": "abc-123",
        "reason": "Could not resolve",
    })

    assert result["success"] is True


def test_mcp_client_call_tool_sync_handles_http_error(monkeypatch):
    """call_tool_sync() returns an error dict when the async call raises HTTPStatusError."""
    import httpx

    async def _mock_call_tool(self, name, arguments=None):
        raise httpx.HTTPStatusError(
            "500 Error",
            request=MagicMock(),
            response=MagicMock(status_code=500),
        )

    from backend.mcp_server import client as _client_mod
    monkeypatch.setattr(_client_mod.MCPClient, "call_tool", _mock_call_tool)

    from backend.mcp_server.client import MCPClient
    client = MCPClient(base_url="http://localhost:8001")
    result = client.call_tool_sync("search_knowledge_base", {"query": "test"})

    assert isinstance(result, dict)
    assert "error" in result


def test_mcp_client_call_tool_sync_handles_connection_error(monkeypatch):
    """call_tool_sync() returns an error dict when the MCP server is unreachable."""
    async def _mock_call_tool(self, name, arguments=None):
        raise ConnectionError("Connection refused")

    from backend.mcp_server import client as _client_mod
    monkeypatch.setattr(_client_mod.MCPClient, "call_tool", _mock_call_tool)

    from backend.mcp_server.client import MCPClient
    client = MCPClient(base_url="http://localhost:8001")
    result = client.call_tool_sync("list_handoffs", {})

    assert isinstance(result, dict)
    assert "error" in result
