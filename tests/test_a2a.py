"""
Tests for A2A protocol schemas, agent cards, and router endpoints.

Uses FastAPI TestClient to test discovery and task endpoints in-process.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.a2a.schemas import AgentCard, AgentSkill, TaskRequest, TaskResponse
from backend.a2a.agent_cards import AGENT_REGISTRY, L1_AGENT_CARD, L2_AGENT_CARD, L3_AGENT_CARD
from backend.a2a.router import router as a2a_router

# Stand up a minimal app with just the A2A router
_app = FastAPI()
_app.include_router(a2a_router)
client = TestClient(_app)


# ─────────────────────────────────────────────
# Schema tests
# ─────────────────────────────────────────────
def test_agent_card_schema():
    """AgentCard must have required fields."""
    card = L1_AGENT_CARD
    assert card.id == "l1_agent"
    assert card.name
    assert card.url.startswith("http://127.0.0.1")
    assert len(card.skills) >= 1


def test_all_three_agent_cards_exist():
    assert "l1_agent" in AGENT_REGISTRY
    assert "l2_agent" in AGENT_REGISTRY
    assert "l3_agent" in AGENT_REGISTRY


def test_agent_skill_has_required_fields():
    for card in AGENT_REGISTRY.values():
        for skill in card.skills:
            assert skill.id
            assert skill.name
            assert skill.description


def test_task_request_schema():
    task = TaskRequest(
        id="test-task-001",
        agent_id="l2_agent",
        input="My VPN is not working",
        context={"query": "VPN not working", "diagnostic_questions": []},
    )
    assert task.id == "test-task-001"
    assert task.agent_id == "l2_agent"


def test_task_response_schema():
    resp = TaskResponse(
        id="test-task-001",
        agent_id="l2_agent",
        status="completed",
        output={"root_cause_analysis": "VPN config mismatch"},
    )
    assert resp.status == "completed"
    assert resp.error is None


# ─────────────────────────────────────────────
# Router endpoint tests
# ─────────────────────────────────────────────
def test_list_agents_returns_three():
    """GET /agents returns all three agent cards."""
    response = client.get("/agents")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 3
    ids = {a["id"] for a in data["agents"]}
    assert ids == {"l1_agent", "l2_agent", "l3_agent"}


def test_get_agent_by_id():
    """GET /agents/l1_agent returns the L1 card."""
    response = client.get("/agents/l1_agent")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "l1_agent"
    assert "skills" in data
    assert len(data["skills"]) >= 1


def test_get_agent_unknown_id_returns_404():
    """GET /agents/unknown_agent returns 404."""
    response = client.get("/agents/unknown_agent")
    assert response.status_code == 404


def test_task_endpoint_l1_agent(monkeypatch):
    """POST /agents/l1_agent/tasks should call run_l1_crew and return TaskResponse."""
    mock_result = {
        "root_cause_hypothesis": "Test hypothesis",
        "confidence": 0.8,
        "resolution_steps": ["Step 1: Test"],
        "verification_steps": ["Verify"],
        "summary": "Test summary",
    }

    def mock_run_l1_crew(ctx):
        return mock_result

    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: mock_result)

    response = client.post(
        "/agents/l1_agent/tasks",
        json={
            "id": "task-abc-123",
            "agent_id": "l1_agent",
            "input": "My laptop is slow",
            "context": {"query": "My laptop is slow"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["agent_id"] == "l1_agent"
    assert data["output"] == mock_result


def test_task_endpoint_unknown_agent_returns_404():
    """POST /agents/unknown/tasks returns 404."""
    response = client.post(
        "/agents/unknown/tasks",
        json={"id": "t1", "agent_id": "unknown", "input": "test"},
    )
    assert response.status_code == 404


# ─────────────────────────────────────────────
# AgentCard metadata tests
# ─────────────────────────────────────────────
def test_agent_card_has_task_endpoint():
    """Each AgentCard must have a task endpoint URL."""
    for card in AGENT_REGISTRY.values():
        assert "tasks" in card.url, f"Agent '{card.id}' URL must contain 'tasks'"
        assert card.url.startswith("http://127.0.0.1"), \
            f"Agent '{card.id}' must bind to 127.0.0.1"


def test_agent_card_has_capabilities():
    """Each AgentCard must have capabilities defined."""
    from backend.a2a.schemas import AgentCapabilities
    for card in AGENT_REGISTRY.values():
        assert isinstance(card.capabilities, AgentCapabilities)
        assert card.capabilities.state_transition_history is True


def test_agent_card_has_multiple_skills():
    """L1, L2, L3 should each have at least one skill."""
    for card in AGENT_REGISTRY.values():
        assert len(card.skills) >= 1, f"Agent '{card.id}' must have at least 1 skill"


# ─────────────────────────────────────────────
# TaskRequest/TaskResponse metadata propagation
# ─────────────────────────────────────────────
def test_task_request_accepts_full_context():
    """TaskRequest must accept the full incident context dict from the spec."""
    context = {
        "incident_id": "INC123",
        "user_query": "VPN is not connecting",
        "l1_analysis": "Basic troubleshooting failed",
        "diagnostic_results": "User confirmed timeout errors",
        "diagnostic_questions": [],
        "diagnostic_answers": [],
        "routing_reason": "Needs L2 specialist",
    }
    task = TaskRequest(
        id="task-123",
        agent_id="l2_agent",
        input="Investigate unresolved VPN authentication failure",
        context=context,
        metadata={
            "source_agent": "l1_agent",
            "resolution_level": "L1",
        },
    )
    assert task.context["incident_id"] == "INC123"
    assert task.context["l1_analysis"] == "Basic troubleshooting failed"
    assert task.metadata["source_agent"] == "l1_agent"


def test_task_response_error_schema():
    """TaskResponse for a failed task must include structured error info."""
    resp = TaskResponse(
        id="task-456",
        agent_id="l3_agent",
        status="failed",
        output={},
        error="AGENT_UNAVAILABLE:L2 agent could not be reached",
        metadata={"error_code": "AGENT_UNAVAILABLE"},
    )
    assert resp.status == "failed"
    assert resp.error is not None
    assert resp.metadata["error_code"] == "AGENT_UNAVAILABLE"


# ─────────────────────────────────────────────
# A2AClient tests
# ─────────────────────────────────────────────
def test_a2a_client_discovers_l1_agent():
    """A2AClient.discover_agent should return the L1 AgentCard from registry."""
    from backend.a2a.client import A2AClient
    c = A2AClient()
    card = c.discover_agent("l1_agent")
    assert card is not None
    assert card.id == "l1_agent"
    assert card.name == "L1 IT Support Agent"


def test_a2a_client_discovers_all_agents():
    """A2AClient.discover_agent should find all three registered agents."""
    from backend.a2a.client import A2AClient
    c = A2AClient()
    for agent_id in ("l1_agent", "l2_agent", "l3_agent"):
        card = c.discover_agent(agent_id)
        assert card is not None, f"Agent '{agent_id}' should be discoverable"


def test_a2a_client_discover_unknown_agent_returns_none():
    """A2AClient.discover_agent should return None for unknown agent."""
    from backend.a2a.client import A2AClient
    c = A2AClient()
    card = c.discover_agent("nonexistent_agent")
    assert card is None


def test_a2a_client_send_task_by_id_delegates(monkeypatch):
    """A2AClient.send_task_by_id_sync should discover agent, send task, return response."""
    from backend.a2a.client import A2AClient
    from backend.a2a.schemas import TaskResponse

    mock_response = TaskResponse(
        id="task-test-001",
        agent_id="l2_agent",
        status="completed",
        output={
            "root_cause_analysis": "VPN config mismatch detected",
            "confidence": 0.85,
            "resolution_steps": ["Step 1: Reconfigure VPN"],
            "verification_steps": ["Test connection"],
            "summary": "L2 found the issue.",
        },
    )

    def mock_send_task_sync(self, agent_card, task):
        assert task.agent_id == "l2_agent"
        assert task.input == "Investigate VPN failure"
        assert task.context["incident_id"] == "INC-001"
        assert task.metadata["source_agent"] == "l1_agent"
        return mock_response

    monkeypatch.setattr("backend.a2a.client.A2AClient.send_task_sync", mock_send_task_sync)

    c = A2AClient()
    response = c.send_task_by_id_sync(
        agent_id="l2_agent",
        input="Investigate VPN failure",
        context={"incident_id": "INC-001", "query": "VPN not connecting"},
        metadata={"source_agent": "l1_agent", "delegation_count": 1},
    )

    assert response.status == "completed"
    assert response.agent_id == "l2_agent"
    assert response.output["root_cause_analysis"] == "VPN config mismatch detected"


def test_a2a_client_send_task_by_id_unknown_agent(monkeypatch):
    """A2AClient.send_task_by_id_sync should return a failed response for unknown agent."""
    from backend.a2a.client import A2AClient

    c = A2AClient()
    response = c.send_task_by_id_sync(
        agent_id="unknown_agent",
        input="test",
        context={},
        metadata={},
    )

    assert response.status == "failed"
    assert response.error is not None
    assert response.metadata.get("error_code") == "INVALID_AGENT_ID"


def test_a2a_client_send_task_by_id_agent_error(monkeypatch):
    """A2AClient.send_task_by_id_sync should handle a failed agent response."""
    from backend.a2a.client import A2AClient
    from backend.a2a.schemas import TaskResponse

    def mock_send_task_sync(self, agent_card, task):
        return TaskResponse(
            id=task.id,
            agent_id=task.agent_id,
            status="failed",
            output={},
            error="Timeout: agent did not respond",
            metadata={"error_code": "TIMEOUT"},
        )

    monkeypatch.setattr("backend.a2a.client.A2AClient.send_task_sync", mock_send_task_sync)

    c = A2AClient()
    response = c.send_task_by_id_sync(
        agent_id="l3_agent",
        input="expert analysis",
        context={"query": "test"},
        metadata={"source_agent": "l2_agent"},
    )

    assert response.status == "failed"
    assert response.error is not None
    assert response.metadata.get("error_code") == "TIMEOUT"


# ─────────────────────────────────────────────
# Router task dispatch tests — L1, L2, L3
# ─────────────────────────────────────────────
def test_task_endpoint_l2_agent(monkeypatch):
    """POST /agents/l2_agent/tasks dispatches to L2 crew."""
    mock_result = {
        "root_cause_analysis": "DNS misconfiguration on router",
        "confidence": 0.75,
        "resolution_steps": ["Flush DNS cache", "Reconfigure DNS servers"],
        "verification_steps": ["Ping external site"],
        "summary": "Specialist analysis complete.",
    }
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: mock_result)

    response = client.post(
        "/agents/l2_agent/tasks",
        json={
            "id": "task-l2-001",
            "agent_id": "l2_agent",
            "input": "Investigate VPN failure",
            "context": {
                "query": "VPN not connecting",
                "l1_resolution": {"resolution_steps": ["Restart device"]},
                "diagnostic_answers": [{"question_id": "d1", "answer": "Timeout error"}],
            },
            "metadata": {"source_agent": "l1_agent", "delegation_count": 1},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["agent_id"] == "l2_agent"
    assert data["output"]["root_cause_analysis"] == "DNS misconfiguration on router"


def test_task_endpoint_l3_agent(monkeypatch):
    """POST /agents/l3_agent/tasks dispatches to L3 crew."""
    mock_result = {
        "root_cause": "Kernel driver conflict causing system instability",
        "confidence": 0.65,
        "advanced_diagnostics": ["Check dmesg for driver errors"],
        "recommended_actions": ["Roll back driver", "Reinstall kernel module"],
        "verification_steps": ["Monitor system stability"],
        "human_handoff_required": False,
        "human_handoff_reason": "",
        "summary": "Expert analysis complete.",
    }
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: mock_result)

    response = client.post(
        "/agents/l3_agent/tasks",
        json={
            "id": "task-l3-001",
            "agent_id": "l3_agent",
            "input": "Escalating to expert support",
            "context": {
                "query": "VPN not connecting",
                "l1_resolution": {},
                "l2_analysis": {"root_cause_analysis": "DNS issue"},
            },
            "metadata": {"source_agent": "l2_agent", "delegation_count": 2},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["output"]["root_cause"] == "Kernel driver conflict causing system instability"


def test_task_endpoint_returns_structured_error_on_crew_failure(monkeypatch):
    """If the crew raises, the task endpoint returns a failed TaskResponse with error metadata."""
    def mock_fail(agent_id, task):
        raise RuntimeError("LLM quota exceeded")

    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew", mock_fail)

    response = client.post(
        "/agents/l1_agent/tasks",
        json={
            "id": "task-err-001",
            "agent_id": "l1_agent",
            "input": "test",
            "context": {"query": "test"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "failed"
    assert data["error"] is not None
    assert "RuntimeError" in data["error"]


def test_task_endpoint_propagates_context_to_crew(monkeypatch):
    """The full context dict must be forwarded to the crew runner."""
    captured_context = {}

    def mock_capture(agent_id, task):
        captured_context.update(task.context)
        captured_context["_agent_id"] = agent_id
        return {"summary": "ok"}

    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew", mock_capture)

    full_context = {
        "query": "My VPN is not connecting",
        "incident_id": "INC-999",
        "l1_resolution": {"resolution_steps": ["Step 1: Restart"]},
        "diagnostic_questions": [{"question_id": "d1", "question": "What error?", "answer": "Timeout"}],
        "diagnostic_answers": [{"question_id": "d1", "answer": "Timeout"}],
        "routing_reason": "Insufficient L1 info",
    }

    response = client.post(
        "/agents/l2_agent/tasks",
        json={
            "id": "task-ctx-001",
            "agent_id": "l2_agent",
            "input": "Please investigate",
            "context": full_context,
            "metadata": {"source_agent": "l1_agent"},
        },
    )
    assert response.status_code == 200
    assert captured_context["query"] == "My VPN is not connecting"
    assert captured_context["incident_id"] == "INC-999"
    assert captured_context["l1_resolution"]["resolution_steps"] == ["Step 1: Restart"]
    assert len(captured_context["diagnostic_questions"]) == 1


def test_task_endpoint_injects_query_from_input():
    """If context has no 'query', the TaskRequest input is injected as the query."""
    from backend.a2a.router import _dispatch_to_crew
    from backend.a2a.schemas import TaskRequest

    # Test injection directly by calling _dispatch_to_crew with a mock crew
    original_run_l1 = None
    try:
        from backend.crews import l1_crew
        original_run_l1 = l1_crew.run_l1_crew
        l1_crew.run_l1_crew = lambda ctx: {"context_seen": ctx.get("query", "")}

        task = TaskRequest(
            id="task-inject-001",
            agent_id="l1_agent",
            input="My laptop is very slow and freezing",
            context={},
            metadata={"source_agent": "langgraph"},
        )
        result = _dispatch_to_crew("l1_agent", task)
        assert result["context_seen"] == "My laptop is very slow and freezing"
    finally:
        if original_run_l1 is not None:
            l1_crew.run_l1_crew = original_run_l1


def test_delegation_chain_metadata_l1_to_l2(monkeypatch):
    """L1→L2 delegation must carry source_agent=l1_agent, delegation_count=1."""
    captured_metadata = {}

    def mock_capture(agent_id, task):
        captured_metadata.update(task.metadata)
        return {"summary": "ok"}

    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew", mock_capture)

    response = client.post(
        "/agents/l2_agent/tasks",
        json={
            "id": "task-deleg-001",
            "agent_id": "l2_agent",
            "input": "L1 escalating",
            "context": {"query": "VPN issue"},
            "metadata": {
                "source_agent": "l1_agent",
                "target_agent": "l2_agent",
                "resolution_level": "L1",
                "delegation_count": 1,
            },
        },
    )
    assert response.status_code == 200
    assert captured_metadata["source_agent"] == "l1_agent"
    assert captured_metadata["target_agent"] == "l2_agent"
    assert captured_metadata["delegation_count"] == 1


def test_delegation_chain_metadata_l2_to_l3(monkeypatch):
    """L2→L3 delegation must carry source_agent=l2_agent, delegation_count=2."""
    captured_metadata = {}

    def mock_capture(agent_id, task):
        captured_metadata.update(task.metadata)
        return {"summary": "ok"}

    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew", mock_capture)

    response = client.post(
        "/agents/l3_agent/tasks",
        json={
            "id": "task-deleg-002",
            "agent_id": "l3_agent",
            "input": "L2 escalating",
            "context": {"query": "VPN issue", "l2_analysis": {}},
            "metadata": {
                "source_agent": "l2_agent",
                "target_agent": "l3_agent",
                "resolution_level": "L2",
                "delegation_count": 2,
            },
        },
    )
    assert response.status_code == 200
    assert captured_metadata["source_agent"] == "l2_agent"
    assert captured_metadata["target_agent"] == "l3_agent"
    assert captured_metadata["delegation_count"] == 2


# ─────────────────────────────────────────────
# Delegation safety guard tests
# ─────────────────────────────────────────────
def test_delegation_blocked_on_backwards_chain(monkeypatch):
    """L2 → L1 (backwards) must be blocked by the delegation guard."""
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: {"summary": "should not reach"})

    response = client.post(
        "/agents/l1_agent/tasks",
        json={
            "id": "task-back-001",
            "agent_id": "l1_agent",
            "input": "L2 trying to go back to L1",
            "context": {"query": "VPN issue"},
            "metadata": {
                "source_agent": "l2_agent",
                "delegation_count": 1,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "failed"
    assert data["metadata"]["error_code"] == "INVALID_DELEGATION"


def test_delegation_blocked_on_excessive_count(monkeypatch):
    """delegation_count > 2 (beyond L1→L2→L3) must be blocked."""
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: {"summary": "should not reach"})

    response = client.post(
        "/agents/l3_agent/tasks",
        json={
            "id": "task-loop-001",
            "agent_id": "l3_agent",
            "input": "L3 trying to loop back",
            "context": {"query": "VPN issue"},
            "metadata": {
                "source_agent": "l3_agent",
                "delegation_count": 3,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "failed"
    assert data["metadata"]["error_code"] == "MAX_DELEGATION_EXCEEDED"


def test_delegation_l1_to_l2_allowed(monkeypatch):
    """L1 → L2 (progressive) must be allowed and reach the crew."""
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: {"root_cause_analysis": "ok", "confidence": 0.5,
                                                 "resolution_steps": [], "summary": "ok"})

    response = client.post(
        "/agents/l2_agent/tasks",
        json={
            "id": "task-ok-001",
            "agent_id": "l2_agent",
            "input": "L1 escalating to L2",
            "context": {"query": "VPN issue"},
            "metadata": {"source_agent": "l1_agent", "delegation_count": 1},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"


def test_delegation_l2_to_l3_allowed(monkeypatch):
    """L2 → L3 (progressive) must be allowed and reach the crew."""
    monkeypatch.setattr("backend.a2a.router._dispatch_to_crew",
                        lambda agent_id, task: {"root_cause": "ok", "confidence": 0.5,
                                                 "recommended_actions": [], "summary": "ok",
                                                 "human_handoff_required": False,
                                                 "human_handoff_reason": ""})

    response = client.post(
        "/agents/l3_agent/tasks",
        json={
            "id": "task-ok-002",
            "agent_id": "l3_agent",
            "input": "L2 escalating to L3",
            "context": {"query": "VPN issue"},
            "metadata": {"source_agent": "l2_agent", "delegation_count": 2},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"


def test_validate_delegation_function_directly():
    """Test _validate_delegation function directly for all scenarios."""
    from backend.a2a.router import _validate_delegation, MAX_DELEGATION_COUNT

    # Valid: L1 → L2
    task_l1_to_l2 = TaskRequest(
        id="t1", agent_id="l2_agent", input="test",
        metadata={"source_agent": "l1_agent", "delegation_count": 1},
    )
    assert _validate_delegation("l2_agent", task_l1_to_l2) is None

    # Valid: L2 → L3
    task_l2_to_l3 = TaskRequest(
        id="t2", agent_id="l3_agent", input="test",
        metadata={"source_agent": "l2_agent", "delegation_count": 2},
    )
    assert _validate_delegation("l3_agent", task_l2_to_l3) is None

    # Invalid: L2 → L1 (backwards)
    task_l2_to_l1 = TaskRequest(
        id="t3", agent_id="l1_agent", input="test",
        metadata={"source_agent": "l2_agent", "delegation_count": 2},
    )
    assert _validate_delegation("l1_agent", task_l2_to_l1) == "INVALID_DELEGATION"

    # Invalid: delegation_count > MAX_DELEGATION_COUNT
    task_exceeded = TaskRequest(
        id="t4", agent_id="l3_agent", input="test",
        metadata={"source_agent": "l2_agent", "delegation_count": MAX_DELEGATION_COUNT + 1},
    )
    assert _validate_delegation("l3_agent", task_exceeded) == "MAX_DELEGATION_EXCEEDED"

    # Valid: langgraph → L1 (source_agent=langgraph, no chain restriction)
    task_langgraph = TaskRequest(
        id="t5", agent_id="l1_agent", input="test",
        metadata={"source_agent": "langgraph", "delegation_count": 0},
    )
    assert _validate_delegation("l1_agent", task_langgraph) is None
