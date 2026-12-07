"""
Tests for the CrewAI crew runners — L1, L2, L3.

Uses monkeypatching to avoid real LLM / network calls during testing.
Validates input/output contracts that LangGraph nodes depend on.

If crewai is not installed, all tests fall through to the fallback path — we
still verify that the crew runners return the correct output schema.
"""
import json
import sys
import pytest

# crewai may not be installed in all environments; create a stub so tests run
try:
    import crewai as _crewai_check
    CREWAI_AVAILABLE = True
except ModuleNotFoundError:
    CREWAI_AVAILABLE = False
    # Inject a minimal stub so imports inside crew files don't hard-fail
    from unittest.mock import MagicMock
    _crewai_stub = MagicMock()
    sys.modules["crewai"] = _crewai_stub


# ─────────────────────────────────────────────
# Helper: build a mock crew that returns canned JSON
# ─────────────────────────────────────────────
class _MockCrewOutput:
    def __init__(self, data: dict):
        self.raw = json.dumps(data)

    def __str__(self):
        return self.raw


class _MockCrew:
    def __init__(self, return_data: dict):
        self._data = return_data

    def kickoff(self, inputs=None):
        return _MockCrewOutput(self._data)


# ─────────────────────────────────────────────
# L1 Crew tests
# ─────────────────────────────────────────────
def test_run_l1_crew_returns_required_keys(monkeypatch):
    """run_l1_crew must return all required LangGraph state keys."""
    from unittest.mock import MagicMock

    import crewai

    mock_output = {
        "root_cause_hypothesis": "Network adapter issue",
        "confidence": 0.7,
        "resolution_steps": ["Restart adapter", "Check cables"],
        "verification_steps": ["Confirm connection"],
        "summary": "Basic steps to try first.",
    }
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: _MockCrew(mock_output))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l1_crew import run_l1_crew
    result = run_l1_crew({"query": "My internet is down", "context": "No relevant docs."})

    assert "root_cause_hypothesis" in result
    assert "confidence" in result
    assert isinstance(result["resolution_steps"], list)
    assert len(result["resolution_steps"]) >= 1
    assert "summary" in result


def test_run_l1_crew_fallback_on_exception(monkeypatch):
    """run_l1_crew falls back to hardcoded result when crewai raises."""
    import crewai
    from unittest.mock import MagicMock
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("LLM unavailable")))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l1_crew import run_l1_crew
    result = run_l1_crew({"query": "test", "context": ""})
    assert "resolution_steps" in result
    assert len(result["resolution_steps"]) > 0


# ─────────────────────────────────────────────
# L2 Crew tests
# ─────────────────────────────────────────────
def test_run_l2_crew_returns_required_keys(monkeypatch):
    import crewai
    from unittest.mock import MagicMock

    mock_output = {
        "root_cause_analysis": "DNS misconfiguration",
        "confidence": 0.75,
        "resolution_steps": ["Flush DNS", "Reconfigure"],
        "verification_steps": ["Ping google.com"],
        "summary": "Specialist steps.",
    }
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: _MockCrew(mock_output))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l2_crew import run_l2_crew
    result = run_l2_crew({
        "query": "VPN not connecting",
        "context": "",
        "l1_resolution": {},
        "diagnostic_questions": [],
        "diagnostic_answers": [],
        "routing_reason": "L1 failed",
    })
    assert "root_cause_analysis" in result
    assert "resolution_steps" in result


def test_run_l2_crew_fallback_on_exception(monkeypatch):
    import crewai
    from unittest.mock import MagicMock
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fail")))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l2_crew import run_l2_crew
    result = run_l2_crew({"query": "test", "context": ""})
    assert "resolution_steps" in result


# ─────────────────────────────────────────────
# L3 Crew tests
# ─────────────────────────────────────────────
def test_run_l3_crew_returns_required_keys(monkeypatch):
    import crewai
    from unittest.mock import MagicMock

    mock_output = {
        "root_cause": "Kernel panic from driver conflict",
        "confidence": 0.5,
        "advanced_diagnostics": ["Run dmesg"],
        "recommended_actions": ["Roll back driver", "Reinstall"],
        "verification_steps": ["Check stability"],
        "human_handoff_required": False,
        "human_handoff_reason": "",
        "summary": "Expert analysis.",
    }
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: _MockCrew(mock_output))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l3_crew import run_l3_crew
    result = run_l3_crew({
        "query": "BSOD on boot",
        "context": "",
        "l1_resolution": {},
        "diagnostic_questions": [],
        "diagnostic_answers": [],
        "l2_analysis": {},
    })
    assert "root_cause" in result
    assert "recommended_actions" in result
    assert "human_handoff_required" in result


def test_run_l3_crew_fallback_on_exception(monkeypatch):
    import crewai
    from unittest.mock import MagicMock
    monkeypatch.setattr(crewai, "Crew", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fail")))
    monkeypatch.setattr(crewai, "Agent", lambda **kw: None)
    monkeypatch.setattr(crewai, "Task", lambda **kw: None)
    monkeypatch.setattr(crewai, "Process", MagicMock(sequential="sequential"))

    from backend.crews.l3_crew import run_l3_crew
    result = run_l3_crew({"query": "test", "context": ""})
    assert "root_cause" in result
    assert "recommended_actions" in result
