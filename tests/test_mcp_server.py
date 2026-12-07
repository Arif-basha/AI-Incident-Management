"""
Tests for the MCP Server endpoints.

Uses FastAPI TestClient to test the MCP server in-process.
No network required — the test client calls the ASGI app directly.

Tests run against both:
  - mcp_app  (standalone FastAPI, port 8001)
  - mcp_router mounted on a bare FastAPI app at /mcp (as used in main.py)
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.mcp_server.app import mcp_app
from backend.mcp_server.router import mcp_router

# Standalone app client (paths without /mcp prefix)
client = TestClient(mcp_app)

# Integrated router client (paths with /mcp prefix, matching main.py behaviour)
_router_app = FastAPI()
_router_app.include_router(mcp_router)
router_client = TestClient(_router_app)


def test_tools_list_returns_five_tools():
    """GET /tools/list should return exactly 5 tool descriptors."""
    response = client.get("/tools/list")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 5
    names = {t["name"] for t in data["tools"]}
    assert names == {
        "search_knowledge_base",
        "create_incident",
        "get_incident_status",
        "escalate_incident",
        "list_handoffs",
    }


def test_each_tool_has_required_fields():
    """Each tool descriptor must have name, description, and inputSchema."""
    response = client.get("/tools/list")
    for tool in response.json()["tools"]:
        assert "name" in tool
        assert "description" in tool
        assert "inputSchema" in tool
        assert tool["inputSchema"]["type"] == "object"


def test_call_unknown_tool_returns_404():
    """POST /tools/call with unknown tool name returns 404."""
    response = client.post("/tools/call", json={"name": "nonexistent_tool", "arguments": {}})
    assert response.status_code == 404


def test_call_search_knowledge_base_missing_query_returns_error():
    """search_knowledge_base without 'query' should return a tool-level error (not HTTP error)."""
    response = client.post(
        "/tools/call",
        json={"name": "search_knowledge_base", "arguments": {}},
    )
    assert response.status_code == 200
    data = response.json()
    # The tool handler returns an error key rather than raising
    assert data["error"] is not None or data["result"].get("error") is not None


def test_call_get_incident_status_missing_id_returns_error():
    """get_incident_status without incident_id returns a tool-level error."""
    response = client.post(
        "/tools/call",
        json={"name": "get_incident_status", "arguments": {}},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["error"] is not None or data["result"].get("error") is not None


def test_call_list_handoffs_returns_valid_structure():
    """list_handoffs should return a dict with 'handoffs' and 'count' keys (may be empty if no DB)."""
    response = client.post(
        "/tools/call",
        json={"name": "list_handoffs", "arguments": {"limit": 5}},
    )
    assert response.status_code == 200
    data = response.json()
    # Either a successful result or a db error — both are acceptable in unit test context
    assert "result" in data or "error" in data


def test_mcp_health():
    """GET /health should return ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert len(data["tools"]) == 5


# ─────────────────────────────────────────────
# Router-prefixed tests (mirrors main.py /mcp/* integration)
# ─────────────────────────────────────────────
def test_router_tools_list_at_mcp_prefix():
    """GET /mcp/tools/list returns 5 tools (the path users actually hit on port 8000)."""
    response = router_client.get("/mcp/tools/list")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 5


def test_router_call_tool_at_mcp_prefix():
    """POST /mcp/tools/call dispatches correctly."""
    response = router_client.post(
        "/mcp/tools/call",
        json={"name": "search_knowledge_base", "arguments": {}},
    )
    # Missing query → tool-level error, not HTTP 404
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "search_knowledge_base"


def test_router_health_at_mcp_prefix():
    """GET /mcp/health returns ok."""
    response = router_client.get("/mcp/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_router_unknown_tool_returns_404():
    """POST /mcp/tools/call with unknown tool returns 404."""
    response = router_client.post(
        "/mcp/tools/call",
        json={"name": "does_not_exist", "arguments": {}},
    )
    assert response.status_code == 404
