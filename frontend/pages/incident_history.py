"""
Incident history page: all user's incidents.
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.incident_card import incident_card


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    st.title("📋 My Incidents")
    st.caption("Click any incident to view details or resume troubleshooting.")
    st.markdown("---")

    incidents = api.get_incident_history(token)

    if not incidents:
        st.info("No incidents found. Create your first incident from the sidebar or dashboard.")
        if st.button("➕ New Incident", type="primary"):
            session_utils.navigate("new_incident")
        return

    # Filters
    col1, col2 = st.columns(2)
    with col1:
        status_filter = st.selectbox(
            "Filter by Status", ["All", "IN_PROGRESS", "RESOLVED", "ESCALATED"],
            key="hist_status_filter"
        )
    with col2:
        search = st.text_input("Search", placeholder="Search by issue...", key="hist_search")

    filtered = incidents
    if status_filter != "All":
        filtered = [i for i in filtered if i.get("status") == status_filter]
    if search:
        filtered = [i for i in filtered if search.lower() in i.get("user_query", "").lower()]

    st.caption(f"Showing {len(filtered)} of {len(incidents)} incidents")
    st.markdown("---")

    for i, inc in enumerate(filtered):
        if incident_card(inc, on_click_key=f"hist_inc_{i}"):
            session_utils.set_active_incident(inc["incident_id"])
            session_utils.navigate("incident_details")
