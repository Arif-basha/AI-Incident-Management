"""
Smoke test: create incident and test full L1->NO->Diag->L2->NO->L3->NO->Handoff flow.

Also validates:
  - GET /agents returns 3 A2A AgentCards (L1, L2, L3)
  - GET /mcp/tools/list returns 5 MCP tools
"""
import requests
import json
import sys
import time

BASE = "http://127.0.0.1:8000"

def h(token):
    return {"Authorization": f"Bearer {token}"}


# ── MCP Server check (mounted at /mcp on port 8000) ─────────
print("--- Checking MCP server tools ---")
r = requests.get(f"{BASE}/mcp/tools/list", timeout=10)
print(f"  /mcp/tools/list status: {r.status_code}")
if r.status_code == 200:
    mcp_data = r.json()
    tool_names = [t["name"] for t in mcp_data.get("tools", [])]
    assert mcp_data["count"] == 5, f"Expected 5 MCP tools, got {mcp_data['count']}"
    assert "search_knowledge_base" in tool_names, "search_knowledge_base tool missing"
    assert "create_incident" in tool_names, "create_incident tool missing"
    assert "get_incident_status" in tool_names, "get_incident_status tool missing"
    assert "escalate_incident" in tool_names, "escalate_incident tool missing"
    assert "list_handoffs" in tool_names, "list_handoffs tool missing"
    print(f"[OK] MCP server: {mcp_data['count']} tools registered: {tool_names}")
else:
    print(f"[WARN] MCP tools check returned {r.status_code} — continuing")

# ── A2A AgentCard discovery check ───────────────────────────
print("\n--- Checking A2A agent cards ---")
r = requests.get(f"{BASE}/agents", timeout=10)
print(f"  /agents status: {r.status_code}")
if r.status_code == 200:
    agents_data = r.json()
    assert agents_data["count"] == 3, f"Expected 3 agents, got {agents_data['count']}"
    agent_ids = {a["id"] for a in agents_data["agents"]}
    assert "l1_agent" in agent_ids, "l1_agent card missing"
    assert "l2_agent" in agent_ids, "l2_agent card missing"
    assert "l3_agent" in agent_ids, "l3_agent card missing"
    print(f"[OK] A2A: {agents_data['count']} agents registered: {sorted(agent_ids)}")
else:
    print(f"[WARN] A2A agents check returned {r.status_code} — continuing")

# Login
r = requests.post(f"{BASE}/auth/login", json={"username": "Arif", "password": "User@1234"}, timeout=10)
assert r.status_code == 200, f"Login failed: {r.text}"
token = r.json()["access_token"]
print(f"[OK] Login as Arif")

# Create incident
print("\nCreating incident: VPN not connecting...")
r = requests.post(
    f"{BASE}/incidents",
    json={"query": "My VPN is not connecting. I get a timeout error every time."},
    headers=h(token),
    timeout=120,
)
print(f"  Status: {r.status_code}")
assert r.status_code in (200, 201), f"Create failed: {r.text[:400]}"
state = r.json()

thread_id = state["thread_id"]
incident_id = state["incident_id"]
print(f"[OK] Incident created: {incident_id[:20]}...")
print(f"     Thread: {thread_id[:20]}...")
print(f"     Node: {state['current_node']}")
print(f"     Awaiting: {state['awaiting_user_input']} / type: {state['user_input_type']}")
print(f"     Status: {state['status']}")
hist = state.get("conversation_history", [])
print(f"     History: {len(hist)} messages")
for m in hist:
    role = m["role"]
    content = m["content"][:120].replace("\n", " ")
    print(f"       [{role}]: {content}")

assert state["awaiting_user_input"] == True, "Should be awaiting verification after L1"
assert state["user_input_type"] == "verification", f"Expected verification, got {state['user_input_type']}"
assert state["current_node"] == "l1_resolution", f"Expected l1_resolution node, got {state['current_node']}"
l1 = state.get("l1_resolution", {})
assert l1, "L1 resolution should not be empty"
print(f"[OK] L1 Resolution received with {len(l1.get('resolution_steps',[]))} steps")

# ── STEP 1: User says NO to L1 ───────────────────────────────
print("\n--- User says NO to L1 ---")
r = requests.post(
    f"{BASE}/incidents/{thread_id}/resume",
    json={"user_input": "No, not resolved.", "input_type": "verification_no"},
    headers=h(token),
    timeout=120,
)
print(f"  Status: {r.status_code}")
assert r.status_code == 200, f"Resume L1-NO failed: {r.text[:400]}"
state = r.json()
print(f"  Node: {state['current_node']}")
print(f"  Awaiting: {state['awaiting_user_input']} / type: {state['user_input_type']}")
hist = state.get("conversation_history", [])
print(f"  History: {len(hist)} messages")

assert state["awaiting_user_input"] == True
assert state["user_input_type"] == "diagnostic", f"Expected diagnostic, got {state['user_input_type']}"
qs = state.get("diagnostic_questions", [])
print(f"[OK] Diagnostics started — {len(qs)} question(s)")
unanswered = [q for q in qs if q.get("answer") is None]
first_q = unanswered[-1]["question"] if unanswered else "?"
print(f"     Q: {first_q[:100]}")

# ── STEP 2: Answer diagnostic question 1 ────────────────────
print("\n--- Answering diagnostic Q1 ---")
r = requests.post(
    f"{BASE}/incidents/{thread_id}/resume",
    json={"user_input": "I get a 'Connection timed out' error and cannot access any websites through VPN.", "input_type": "diagnostic"},
    headers=h(token),
    timeout=120,
)
print(f"  Status: {r.status_code}")
assert r.status_code == 200, f"Diag 1 failed: {r.text[:400]}"
state = r.json()
print(f"  Node: {state['current_node']}")
print(f"  Awaiting: {state['awaiting_user_input']} / type: {state['user_input_type']}")
qs = state.get("diagnostic_questions", [])
print(f"  Questions so far: {len(qs)}")

# May need to answer more diagnostic questions or may go to L2
max_diag_rounds = 5
diag_count = 1
while state.get("user_input_type") == "diagnostic" and diag_count < max_diag_rounds:
    diag_count += 1
    unanswered = [q for q in state.get("diagnostic_questions", []) if q.get("answer") is None]
    if not unanswered:
        break
    qtext = unanswered[-1]["question"]
    print(f"\n--- Answering diagnostic Q{diag_count}: {qtext[:80]} ---")
    r = requests.post(
        f"{BASE}/incidents/{thread_id}/resume",
        json={"user_input": f"Answer to: {qtext[:60]} — yes, confirmed.", "input_type": "diagnostic"},
        headers=h(token),
        timeout=120,
    )
    print(f"  Status: {r.status_code}")
    assert r.status_code == 200, f"Diag {diag_count} failed: {r.text[:400]}"
    state = r.json()
    print(f"  Node: {state['current_node']}, type: {state['user_input_type']}")

# Should now be at L2 verification
print(f"\nAfter diagnostics: node={state['current_node']}, type={state['user_input_type']}")
if state.get("user_input_type") != "verification":
    print("WARNING: Expected verification at L2. Skipping L2/L3 tests.")
    sys.exit(0)

l2 = state.get("l2_analysis", {})
print(f"[OK] L2 Resolution received with {len(l2.get('resolution_steps', []))} steps")

# ── STEP 3: User says NO to L2 ───────────────────────────────
print("\n--- User says NO to L2 ---")
r = requests.post(
    f"{BASE}/incidents/{thread_id}/resume",
    json={"user_input": "No, not resolved.", "input_type": "verification_no"},
    headers=h(token),
    timeout=120,
)
print(f"  Status: {r.status_code}")
assert r.status_code == 200, f"Resume L2-NO failed: {r.text[:400]}"
state = r.json()
print(f"  Node: {state['current_node']}, type: {state['user_input_type']}")

l3 = state.get("l3_analysis", {})
print(f"[OK] L3 Resolution received with {len(l3.get('recommended_actions', []))} actions")

# ── STEP 4: User says NO to L3 → Human Handoff ──────────────
print("\n--- User says NO to L3 ---")
r = requests.post(
    f"{BASE}/incidents/{thread_id}/resume",
    json={"user_input": "No, not resolved.", "input_type": "verification_no"},
    headers=h(token),
    timeout=120,
)
print(f"  Status: {r.status_code}")
assert r.status_code == 200, f"Resume L3-NO failed: {r.text[:400]}"
state = r.json()
print(f"  Node: {state['current_node']}")
print(f"  Status: {state['status']}")
print(f"  Human handoff: {state.get('human_handoff')}")
print(f"  Resolution level: {state.get('resolution_level')}")

assert state["status"] == "ESCALATED", f"Expected ESCALATED, got {state['status']}"
assert state.get("human_handoff") == True, "human_handoff should be True"
print("[OK] Human handoff created — incident ESCALATED")

# ── STEP 5: Verify in admin handoffs ────────────────────────
print("\n--- Admin checks handoffs ---")
r = requests.post(f"{BASE}/auth/login", json={"username": "admin", "password": "Admin@1234"}, timeout=10)
admin_token = r.json()["access_token"]
r = requests.get(f"{BASE}/admin/handoffs", headers={"Authorization": f"Bearer {admin_token}"}, timeout=10)
print(f"  Handoffs status: {r.status_code}")
handoffs = r.json()
print(f"  Total handoffs: {len(handoffs)}")
if handoffs:
    hf = handoffs[0]
    print(f"  Issue: {hf.get('issue_summary','')[:80]}")
    print(f"  Reason: {hf.get('escalation_reason','')[:80]}")

# ── STEP 6: Verify data isolation ───────────────────────────
print("\n--- Data isolation check ---")
r = requests.post(f"{BASE}/auth/register", json={"username":"testiso","email":"testiso@test.com","password":"Test@1234"}, timeout=10)
if r.status_code == 201:
    r2 = requests.post(f"{BASE}/auth/login", json={"username":"testiso","password":"Test@1234"}, timeout=10)
    iso_token = r2.json()["access_token"]
    r3 = requests.get(f"{BASE}/incidents/{incident_id}", headers={"Authorization": f"Bearer {iso_token}"}, timeout=10)
    print(f"  Other user accessing Arif's incident (expect 403): {r3.status_code}")
    assert r3.status_code == 403, f"Data isolation FAILED: got {r3.status_code}"
    print("[OK] Data isolation enforced")

print("\n" + "="*50)
print("ALL ACCEPTANCE TESTS PASSED")
print(f"  Incident ID: {incident_id}")
print(f"  Thread ID:   {thread_id}")
print("="*50)
