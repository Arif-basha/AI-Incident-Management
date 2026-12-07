"""
Tests for A2A delegation at the LangGraph node level.

Verifies that l1_resolution_node, l2_resolution_node, and l3_resolution_node
delegate to the L1/L2/L3 agents through the A2A client (_send_a2a_task)
rather than calling the CrewAI crews directly.

Mocks backend.graph.nodes._send_a2a_task to avoid real HTTP calls.
"""
from backend.a2a.schemas import TaskResponse, TaskRequest
from backend.graph.state import IncidentState


def _base_state(**kwargs):
    """Build a minimal IncidentState for testing."""
    base = {
        "query": "My VPN is not connecting",
        "user_id": 1,
        "incident_id": "inc-test-001",
        "thread_id": "thread-test-001",
        "retrieved_documents": [],
        "context": "VPN connection timed out",
        "conversation_history": [{"role": "user", "content": "My VPN is not connecting"}],
        "l1_resolution": {},
        "user_resolved": None,
        "diagnostic_questions": [],
        "diagnostic_questions_text": "",
        "diagnostic_answers": [],
        "asked_questions": [],
        "routing_decision": "",
        "routing_confidence": 0.0,
        "routing_reason": "",
        "missing_information": [],
        "l2_analysis": {},
        "l2_resolved": None,
        "l3_analysis": {},
        "l3_resolved": None,
        "human_handoff": False,
        "human_handoff_reason": "",
        "final_response": "",
        "status": "IN_PROGRESS",
        "resolution_level": "",
        "current_node": "start",
        "awaiting_user_input": False,
        "user_input_type": "none",
        "diagnostic_round": 0,
        "max_diagnostic_rounds": 3,
    }
    base.update(kwargs)
    return base


# ─── L1 delegation tests ─────────────────────────────────────────

def test_l1_node_delegates_via_a2a(monkeypatch):
    """l1_resolution_node should call _send_a2a_task with agent_id='l1_agent'."""
    mock_output = {
        "root_cause_hypothesis": "VPN server unreachable",
        "confidence": 0.75,
        "resolution_steps": ["Step 1: Check VPN credentials", "Step 2: Restart VPN service"],
        "verification_steps": ["Confirm connection"],
        "summary": "Try these basic steps.",
    }

    captured_args = {}

    def mock_send_a2a(agent_id, input_text, context, metadata):
        captured_args["agent_id"] = agent_id
        captured_args["input"] = input_text
        captured_args["context"] = context
        captured_args["metadata"] = metadata
        return mock_output

    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", mock_send_a2a)

    state = _base_state()

    from backend.graph.nodes import l1_resolution_node
    result = l1_resolution_node(state)

    # Verify A2A delegation happened
    assert captured_args["agent_id"] == "l1_agent"
    assert captured_args["input"] == "My VPN is not connecting"
    assert captured_args["context"]["query"] == "My VPN is not connecting"
    assert captured_args["context"]["incident_id"] == "inc-test-001"
    assert captured_args["context"]["context"] == "VPN connection timed out"
    assert captured_args["metadata"]["source_agent"] == "langgraph"
    assert captured_args["metadata"]["resolution_level"] == "L1"
    assert captured_args["metadata"]["delegation_count"] == 0

    # Verify node produces the right state
    assert result["l1_resolution"] == mock_output
    assert result["awaiting_user_input"] is True
    assert result["user_input_type"] == "verification"
    assert result["current_node"] == "l1_resolution"


def test_l1_node_fallback_when_a2a_fails(monkeypatch):
    """l1_resolution_node should use fallback when A2A returns None."""
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: None)

    state = _base_state()

    from backend.graph.nodes import l1_resolution_node
    result = l1_resolution_node(state)

    assert result["l1_resolution"]["root_cause_hypothesis"].startswith("Unable to determine root cause")
    assert len(result["l1_resolution"]["resolution_steps"]) >= 3
    assert result["awaiting_user_input"] is True


def test_l1_node_fallback_when_a2a_returns_none(monkeypatch):
    """l1_resolution_node should use fallback when _send_a2a_task returns None."""
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: None)

    state = _base_state()

    from backend.graph.nodes import l1_resolution_node
    result = l1_resolution_node(state)

    assert result["l1_resolution"]["confidence"] == 0.0
    assert result["awaiting_user_input"] is True


def test_l1_node_does_not_call_crew_directly(monkeypatch):
    """l1_resolution_node must NOT call run_l1_crew directly — it should only use A2A."""
    called_directly = []
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: {"resolution_steps": []})
    monkeypatch.setattr(
        "backend.crews.l1_crew.run_l1_crew",
        lambda ctx: called_directly.append(True) or {"resolution_steps": []},
    )

    state = _base_state()
    from backend.graph.nodes import l1_resolution_node
    l1_resolution_node(state)

    assert not called_directly, "L1 node called run_l1_crew directly instead of via A2A"


# ─── L2 delegation tests ─────────────────────────────────────────

def test_l2_node_delegates_via_a2a(monkeypatch):
    """l2_resolution_node should call _send_a2a_task with agent_id='l2_agent'."""
    mock_output = {
        "root_cause_analysis": "VPN tunnel MTU mismatch",
        "confidence": 0.82,
        "resolution_steps": ["Step 1: Lower MTU to 1200", "Step 2: Reset tunnel"],
        "verification_steps": ["Test VPN connection"],
        "summary": "MTU issue found.",
    }

    captured_args = {}

    def mock_send_a2a(agent_id, input_text, context, metadata):
        captured_args["agent_id"] = agent_id
        captured_args["input"] = input_text
        captured_args["context"] = context
        captured_args["metadata"] = metadata
        return mock_output

    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", mock_send_a2a)

    state = _base_state(
        l1_resolution={"resolution_steps": ["Restart device"], "summary": "Basic steps tried"},
        diagnostic_questions=[{"question_id": "d1", "question": "What error?", "answer": "Timeout"}],
        diagnostic_answers=[{"question_id": "d1", "answer": "Timeout"}],
        routing_reason="L1 steps failed, needs specialist analysis",
    )

    from backend.graph.nodes import l2_resolution_node
    result = l2_resolution_node(state)

    assert captured_args["agent_id"] == "l2_agent"
    # L2 receives full context including L1 analysis and diagnostic Q&A
    assert captured_args["context"]["l1_resolution"] == state["l1_resolution"]
    assert captured_args["context"]["diagnostic_questions"] == state["diagnostic_questions"]
    assert captured_args["context"]["diagnostic_answers"] == state["diagnostic_answers"]
    assert captured_args["context"]["routing_reason"] == "L1 steps failed, needs specialist analysis"
    assert captured_args["metadata"]["source_agent"] == "l1_agent"
    assert captured_args["metadata"]["delegation_count"] == 1

    assert result["l2_analysis"] == mock_output
    assert result["l2_resolved"] is None
    assert result["current_node"] == "l2_resolution"
    assert result["awaiting_user_input"] is True


def test_l2_node_fallback_when_a2a_fails(monkeypatch):
    """l2_resolution_node should use fallback when _send_a2a_task returns None."""
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: None)

    state = _base_state()

    from backend.graph.nodes import l2_resolution_node
    result = l2_resolution_node(state)

    assert result["l2_analysis"]["root_cause_analysis"].startswith("Unable to generate L2")
    assert result["awaiting_user_input"] is True


def test_l2_node_does_not_call_crew_directly(monkeypatch):
    """l2_resolution_node must NOT call run_l2_crew directly — it should only use A2A."""
    called_directly = []
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: {"resolution_steps": []})
    monkeypatch.setattr(
        "backend.crews.l2_crew.run_l2_crew",
        lambda ctx: called_directly.append(True) or {"resolution_steps": []},
    )

    state = _base_state()
    from backend.graph.nodes import l2_resolution_node
    l2_resolution_node(state)

    assert not called_directly, "L2 node called run_l2_crew directly instead of via A2A"


# ─── L3 delegation tests ─────────────────────────────────────────

def test_l3_node_delegates_via_a2a(monkeypatch):
    """l3_resolution_node should call _send_a2a_task with agent_id='l3_agent'."""
    mock_output = {
        "root_cause": "Firmware bug in VPN concentrator",
        "confidence": 0.90,
        "advanced_diagnostics": ["Check firmware version"],
        "recommended_actions": ["Update firmware", "Contact vendor"],
        "verification_steps": ["Verify stability"],
        "human_handoff_required": False,
        "human_handoff_reason": "",
        "summary": "Firmware issue found.",
    }

    captured_args = {}

    def mock_send_a2a(agent_id, input_text, context, metadata):
        captured_args["agent_id"] = agent_id
        captured_args["input"] = input_text
        captured_args["context"] = context
        captured_args["metadata"] = metadata
        return mock_output

    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", mock_send_a2a)

    state = _base_state(
        l1_resolution={"root_cause_hypothesis": "L1 tried"},
        l2_analysis={"root_cause_analysis": "Specialist analysis done"},
        diagnostic_questions=[{"question_id": "d1", "question": "Q?", "answer": "A"}],
        diagnostic_answers=[{"question_id": "d1", "answer": "A"}],
    )

    from backend.graph.nodes import l3_resolution_node
    result = l3_resolution_node(state)

    assert captured_args["agent_id"] == "l3_agent"
    # L3 receives accumulated context from L1 and L2
    assert captured_args["context"]["l1_resolution"] == state["l1_resolution"]
    assert captured_args["context"]["l2_analysis"] == state["l2_analysis"]
    assert captured_args["context"]["diagnostic_questions"] == state["diagnostic_questions"]
    assert captured_args["metadata"]["source_agent"] == "l2_agent"
    assert captured_args["metadata"]["delegation_count"] == 2

    assert result["l3_analysis"] == mock_output
    assert result["l3_resolved"] is None
    assert result["current_node"] == "l3_resolution"
    assert result["awaiting_user_input"] is True


def test_l3_node_fallback_when_a2a_fails(monkeypatch):
    """l3_resolution_node should use fallback when _send_a2a_task returns None."""
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: None)

    state = _base_state()

    from backend.graph.nodes import l3_resolution_node
    result = l3_resolution_node(state)

    assert result["l3_analysis"]["root_cause"].startswith("Complex issue")
    assert result["awaiting_user_input"] is True


def test_l3_node_does_not_call_crew_directly(monkeypatch):
    """l3_resolution_node must NOT call run_l3_crew directly — it should only use A2A."""
    called_directly = []
    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", lambda *a, **kw: {"recommended_actions": []})
    monkeypatch.setattr(
        "backend.crews.l3_crew.run_l3_crew",
        lambda ctx: called_directly.append(True) or {"recommended_actions": []},
    )

    state = _base_state()
    from backend.graph.nodes import l3_resolution_node
    l3_resolution_node(state)

    assert not called_directly, "L3 node called run_l3_crew directly instead of via A2A"


# ─── Context propagation tests ───────────────────────────────────

def test_l2_receives_l1_analysis_in_context(monkeypatch):
    """When L1 delegates to L2, the L1 resolution must be in the TaskRequest context."""
    state = _base_state(
        l1_resolution={
            "root_cause_hypothesis": "VPN config issue",
            "resolution_steps": ["Restart VPN", "Check credentials"],
        },
        diagnostic_questions=[{"question_id": "d1", "question": "What error?", "answer": "Timeout"}],
        diagnostic_answers=[{"question_id": "d1", "answer": "Timeout"}],
        routing_reason="Needs L2",
    )

    captured = {}

    def mock_send_a2a(agent_id, input_text, context, metadata):
        captured["context"] = context
        captured["metadata"] = metadata
        return {"root_cause_analysis": "test", "confidence": 0.5,
                "resolution_steps": ["S1"], "verification_steps": ["V"],
                "summary": "s"}

    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", mock_send_a2a)

    from backend.graph.nodes import l2_resolution_node
    l2_resolution_node(state)

    ctx = captured["context"]
    assert ctx["l1_resolution"]["root_cause_hypothesis"] == "VPN config issue"
    assert ctx["diagnostic_questions"][0]["answer"] == "Timeout"
    assert ctx["incident_id"] == "inc-test-001"
    assert ctx["user_id"] == 1


def test_l3_receives_l2_analysis_in_context(monkeypatch):
    """When L2 delegates to L3, the L2 analysis must be in the TaskRequest context."""
    state = _base_state(
        l1_resolution={"root_cause_hypothesis": "L1 tried"},
        l2_analysis={"root_cause_analysis": "DNS issue", "resolution_steps": ["Flush DNS"]},
        diagnostic_questions=[{"question_id": "d1", "question": "Q?", "answer": "A"}],
        diagnostic_answers=[{"question_id": "d1", "answer": "A"}],
    )

    captured = {}

    def mock_send_a2a(agent_id, input_text, context, metadata):
        captured["context"] = context
        captured["metadata"] = metadata
        return {"root_cause": "test", "confidence": 0.5,
                "advanced_diagnostics": [], "recommended_actions": ["A1"],
                "verification_steps": ["V"], "human_handoff_required": False,
                "human_handoff_reason": "", "summary": "s"}

    monkeypatch.setattr("backend.graph.nodes._send_a2a_task", mock_send_a2a)

    from backend.graph.nodes import l3_resolution_node
    l3_resolution_node(state)

    ctx = captured["context"]
    assert ctx["l2_analysis"]["root_cause_analysis"] == "DNS issue"
    assert ctx["l1_resolution"]["root_cause_hypothesis"] == "L1 tried"
    assert ctx["diagnostic_questions"][0]["answer"] == "A"


# ─── A2A client integration tests ────────────────────────────────

def test_send_a2a_task_builds_correct_task():
    """_send_a2a_task should build a TaskRequest with correct id, agent_id, context, metadata."""
    from backend.a2a.client import A2AClient
    from unittest.mock import patch, MagicMock

    mock_response = TaskResponse(
        id="task-built-001",
        agent_id="l2_agent",
        status="completed",
        output={"summary": "done"},
    )

    with patch.object(A2AClient, "send_task_by_id_sync", return_value=mock_response) as mock_method:
        from backend.graph.nodes import _send_a2a_task

        result = _send_a2a_task(
            agent_id="l2_agent",
            input_text="Investigate VPN failure",
            context={"query": "VPN not working", "incident_id": "INC-001"},
            metadata={"source_agent": "l1_agent", "delegation_count": 1},
        )

        # Verify send_task_by_id_sync was called with correct args
        mock_method.assert_called_once()
        call_kwargs = mock_method.call_args.kwargs
        assert call_kwargs["agent_id"] == "l2_agent"
        assert call_kwargs["input"] == "Investigate VPN failure"
        assert call_kwargs["context"]["query"] == "VPN not working"
        assert call_kwargs["metadata"]["source_agent"] == "l1_agent"
        assert call_kwargs["metadata"]["delegation_count"] == 1

        # Verify the returned output
        assert result == {"summary": "done"}


def test_send_a2a_task_returns_none_on_failure():
    """_send_a2a_task should return None when the agent response status is 'failed'."""
    from backend.a2a.client import A2AClient
    from unittest.mock import patch

    mock_response = TaskResponse(
        id="task-fail-001",
        agent_id="l2_agent",
        status="failed",
        output={},
        error="Agent crashed",
        metadata={"error_code": "AGENT_ERROR"},
    )

    with patch.object(A2AClient, "send_task_by_id_sync", return_value=mock_response):
        from backend.graph.nodes import _send_a2a_task

        result = _send_a2a_task(
            agent_id="l2_agent",
            input_text="test",
            context={},
            metadata={},
        )

        assert result is None


def test_send_a2a_task_returns_none_on_exception():
    """_send_a2a_task should return None when send_task_by_id_sync raises."""
    from backend.a2a.client import A2AClient
    from unittest.mock import patch

    with patch.object(A2AClient, "send_task_by_id_sync", side_effect=ConnectionError("Network unreachable")):
        from backend.graph.nodes import _send_a2a_task

        result = _send_a2a_task(
            agent_id="l2_agent",
            input_text="test",
            context={},
            metadata={},
        )

        assert result is None
