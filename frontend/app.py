"""
AI Incident Management - Main Streamlit Application Entry Point.
Handles login, registration, and routing to user/admin interfaces.
"""
import sys
from pathlib import Path

# Ensure the project root is in path so `backend` and `frontend` packages resolve
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.sidebar import render_user_sidebar, render_admin_sidebar

st.set_page_config(
    page_title="AI Incident Management",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# Login / Register Screen
# ─────────────────────────────────────────────
def _render_login() -> None:
    # Center the login card
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown(
            """
            <div style='text-align:center;padding:24px 0 16px;'>
                <h1 style='font-size:32px;font-weight:700;'>🤖 AI Incident Management</h1>
                <p style='color:#57606a;font-size:16px;'>Enterprise IT Troubleshooting Platform</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab1, tab2 = st.tabs(["🔐 Login", "📝 Register"])

        with tab1:
            with st.form("login_form"):
                username = st.text_input("Username or Email", placeholder="your-username")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submit = st.form_submit_button("Login", use_container_width=True, type="primary")

            if submit:
                if not username or not password:
                    st.error("Please enter username and password.")
                else:
                    backend_ok = api.check_backend()
                    if not backend_ok:
                        st.error("❌ Backend is offline. Please start the backend server first:\n```\nuvicorn backend.api.main:app --reload\n```")
                    else:
                        with st.spinner("Authenticating..."):
                            result = api.login(username, password)
                        if result["status_code"] == 200:
                            data = result["data"]
                            auth_utils.set_auth(
                                token=data["access_token"],
                                user={
                                    "id": data["user_id"],
                                    "username": data["username"],
                                    "role": data["role"],
                                },
                            )
                            # Route based on role
                            if data["role"] == "admin":
                                session_utils.navigate("admin_dashboard")
                            else:
                                session_utils.navigate("user_dashboard")
                        else:
                            error_msg = result["data"].get("detail", "Login failed")
                            st.error(f"❌ {error_msg}")

        with tab2:
            with st.form("register_form"):
                reg_username = st.text_input("Username", placeholder="your-username", key="reg_user")
                reg_email = st.text_input("Email", placeholder="you@company.com", key="reg_email")
                reg_password = st.text_input("Password (min 8 chars)", type="password", key="reg_pass")
                reg_submit = st.form_submit_button("Register", use_container_width=True, type="primary")

            if reg_submit:
                if not all([reg_username, reg_email, reg_password]):
                    st.error("All fields are required.")
                elif len(reg_password) < 8:
                    st.error("Password must be at least 8 characters.")
                else:
                    with st.spinner("Creating account..."):
                        result = api.register(reg_username, reg_email, reg_password)
                    if result["status_code"] == 201:
                        st.success("✅ Account created! You can now login.")
                    else:
                        error_msg = result["data"].get("detail", "Registration failed")
                        st.error(f"❌ {error_msg}")

        # Backend status
        st.markdown("---")
        backend_ok = api.check_backend()
        if backend_ok:
            st.success("✅ Backend Online")
        else:
            st.error("❌ Backend Offline — run: `uvicorn backend.api.main:app --reload`")


# ─────────────────────────────────────────────
# Main Router
# ─────────────────────────────────────────────
def main() -> None:
    current_page = session_utils.get_current_page()

    # Not authenticated → login
    if not auth_utils.is_authenticated():
        _render_login()
        return

    role = auth_utils.get_role()

    # ── USER interface ───────────────────────────────────────
    if role == "user":
        incidents = api.get_incident_history(auth_utils.get_token())
        render_user_sidebar(incidents)

        user_pages = {
            "user_dashboard": _import_page("user_dashboard"),
            "new_incident": _import_page("new_incident"),
            "incident_history": _import_page("incident_history"),
            "incident_details": _import_page("incident_details"),
        }

        page_key = current_page if current_page in user_pages else "user_dashboard"
        user_pages[page_key].render()

    # ── ADMIN interface ──────────────────────────────────────
    elif role == "admin":
        render_admin_sidebar()

        admin_pages = {
            "admin_dashboard": _import_page("admin_dashboard"),
            "human_handoffs": _import_page("human_handoffs"),
            "all_incidents": _import_page("all_incidents"),
            "admin_incident_detail": _import_page("admin_incident_detail"),
            "analytics": _import_page("analytics"),
            "evaluation": _import_page("evaluation"),
            "users": _import_page("users"),
            "system": _import_page("system"),
            "frameworks": _import_page("frameworks"),
        }

        page_key = current_page if current_page in admin_pages else "admin_dashboard"
        admin_pages[page_key].render()
    else:
        auth_utils.clear_auth()
        st.rerun()


def _import_page(name: str):
    import importlib
    return importlib.import_module(f"frontend._pages.{name}")


# Streamlit runs the entire script on every interaction; call main() unconditionally
main()
