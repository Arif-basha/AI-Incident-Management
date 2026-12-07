"""
Frontend API client: all calls to the FastAPI backend.
"""
import logging
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import ReadTimeout

logger = logging.getLogger(__name__)

BACKEND_URL = "http://127.0.0.1:8000"


def _headers(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(username: str, email: str, password: str) -> Dict[str, Any]:
    resp = requests.post(
        f"{BACKEND_URL}/auth/register",
        json={"username": username, "email": email, "password": password},
        timeout=10,
    )
    return {"status_code": resp.status_code, "data": resp.json()}


def login(username: str, password: str) -> Dict[str, Any]:
    resp = requests.post(
        f"{BACKEND_URL}/auth/login",
        json={"username": username, "password": password},
        timeout=10,
    )
    return {"status_code": resp.status_code, "data": resp.json()}


def get_me(token: str) -> Dict[str, Any]:
    resp = requests.get(
        f"{BACKEND_URL}/auth/me",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else {}


def create_incident(token: str, query: str) -> Dict[str, Any]:
    resp = requests.post(
        f"{BACKEND_URL}/incidents",
        json={"query": query},
        headers=_headers(token),
        timeout=120,  # LLM can be slow
    )
    if resp.status_code in (200, 201):
        return resp.json()
    raise RuntimeError(f"Create incident failed: {resp.status_code} {resp.text[:200]}")


def resume_incident(
    token: str,
    thread_id: str,
    user_input: str,
    input_type: str,
    resolved: Optional[bool] = None,
) -> Dict[str, Any]:
    payload = {"user_input": user_input, "input_type": input_type, "resolved": resolved}
    resp = requests.post(
        f"{BACKEND_URL}/incidents/{thread_id}/resume",
        json=payload,
        headers=_headers(token),
        timeout=120,
    )
    if resp.status_code == 200:
        return resp.json()
    raise RuntimeError(f"Resume incident failed: {resp.status_code} {resp.text[:200]}")


def get_incident_history(token: str) -> List[Dict]:
    resp = requests.get(
        f"{BACKEND_URL}/incidents/history",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else []


def get_incident_detail(token: str, incident_id: str) -> Optional[Dict]:
    resp = requests.get(
        f"{BACKEND_URL}/incidents/{incident_id}",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else None


def get_user_stats(token: str) -> Dict:
    resp = requests.get(
        f"{BACKEND_URL}/incidents/stats",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else {}


# ── Admin endpoints ──────────────────────────────────────────
def admin_dashboard(token: str) -> Dict:
    resp = requests.get(f"{BACKEND_URL}/admin/dashboard", headers=_headers(token), timeout=10)
    return resp.json() if resp.status_code == 200 else {}


def admin_all_incidents(token: str, **params) -> List[Dict]:
    resp = requests.get(
        f"{BACKEND_URL}/admin/incidents",
        headers=_headers(token),
        params=params,
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else []


def admin_get_incident(token: str, incident_id: str) -> Optional[Dict]:
    resp = requests.get(
        f"{BACKEND_URL}/admin/incidents/{incident_id}",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else None


def admin_get_handoffs(token: str, resolved: Optional[bool] = None) -> List[Dict]:
    params = {}
    if resolved is not None:
        params["resolved"] = resolved
    resp = requests.get(
        f"{BACKEND_URL}/admin/handoffs",
        headers=_headers(token),
        params=params,
        timeout=10,
    )
    return resp.json() if resp.status_code == 200 else []


def admin_take_ownership(token: str, incident_id: str) -> Dict:
    resp = requests.post(
        f"{BACKEND_URL}/admin/incidents/{incident_id}/take-ownership",
        headers=_headers(token),
        timeout=10,
    )
    return resp.json()


def admin_resolve_incident(token: str, incident_id: str, notes: str = "") -> Dict:
    resp = requests.post(
        f"{BACKEND_URL}/admin/incidents/{incident_id}/resolve",
        json={"agent_notes": notes},
        headers=_headers(token),
        timeout=10,
    )
    return resp.json()


def admin_add_notes(token: str, incident_id: str, notes: str) -> Dict:
    resp = requests.post(
        f"{BACKEND_URL}/admin/incidents/{incident_id}/notes",
        json={"notes": notes},
        headers=_headers(token),
        timeout=10,
    )
    return resp.json()


def admin_analytics(token: str) -> Dict:
    resp = requests.get(f"{BACKEND_URL}/admin/analytics", headers=_headers(token), timeout=10)
    return resp.json() if resp.status_code == 200 else {}


def admin_list_users(token: str) -> List[Dict]:
    resp = requests.get(f"{BACKEND_URL}/admin/users", headers=_headers(token), timeout=10)
    return resp.json() if resp.status_code == 200 else []


def admin_update_user(token: str, user_id: int, **kwargs) -> Dict:
    resp = requests.patch(
        f"{BACKEND_URL}/admin/users/{user_id}",
        json=kwargs,
        headers=_headers(token),
        timeout=10,
    )
    return resp.json()


def admin_get_evaluations(token: str) -> Dict:
    resp = requests.get(f"{BACKEND_URL}/admin/evaluations", headers=_headers(token), timeout=30)
    return resp.json() if resp.status_code == 200 else {}


def admin_run_evaluation(token: str) -> Dict:
    resp = requests.post(
        f"{BACKEND_URL}/admin/evaluations/run",
        headers=_headers(token),
        timeout=600,  # Evaluation can take a while
    )
    return resp.json() if resp.status_code == 200 else {"error": resp.text}


def system_health(token: str) -> Dict:
    try:
        resp = requests.get(
            f"{BACKEND_URL}/system/health",
            headers=_headers(token),
            timeout=30,
        )
        return resp.json() if resp.status_code == 200 else {"backend": "error"}
    except ReadTimeout:
        logger.warning("system_health request timed out")
        return {"backend": "timeout"}
    except Exception as exc:
        logger.warning("system_health request failed: %s", exc)
        return {"backend": "error"}


def check_backend() -> bool:
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=3)
        return resp.status_code == 200
    except Exception:
        return False


# ── MCP endpoints ─────────────────────────────────────────────
def mcp_list_tools(token: str) -> Dict:
    """Return the MCP tool list from /mcp/tools/list."""
    try:
        resp = requests.get(f"{BACKEND_URL}/mcp/tools/list", headers=_headers(token), timeout=10)
        return resp.json() if resp.status_code == 200 else {"tools": [], "count": 0, "error": resp.status_code}
    except Exception as exc:
        logger.error("mcp_list_tools failed: %s", exc)
        return {"tools": [], "count": 0, "error": str(exc)}


def mcp_health(token: str) -> Dict:
    """Return MCP server health from /mcp/health."""
    try:
        resp = requests.get(f"{BACKEND_URL}/mcp/health", headers=_headers(token), timeout=10)
        return resp.json() if resp.status_code == 200 else {"status": "error", "code": resp.status_code}
    except Exception as exc:
        logger.error("mcp_health failed: %s", exc)
        return {"status": "unreachable", "error": str(exc)}


# ── A2A endpoints ─────────────────────────────────────────────
def a2a_list_agents(token: str) -> Dict:
    """Return the A2A agent registry from /agents."""
    try:
        resp = requests.get(f"{BACKEND_URL}/agents", headers=_headers(token), timeout=10)
        return resp.json() if resp.status_code == 200 else {"agents": [], "count": 0, "error": resp.status_code}
    except Exception as exc:
        logger.error("a2a_list_agents failed: %s", exc)
        return {"agents": [], "count": 0, "error": str(exc)}


def a2a_get_agent(token: str, agent_id: str) -> Dict:
    """Return a single A2A AgentCard from /agents/{agent_id}."""
    try:
        resp = requests.get(f"{BACKEND_URL}/agents/{agent_id}", headers=_headers(token), timeout=10)
        return resp.json() if resp.status_code == 200 else {}
    except Exception as exc:
        logger.error("a2a_get_agent failed: %s", exc)
        return {}
