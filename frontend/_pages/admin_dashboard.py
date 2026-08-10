"""
Admin dashboard page.
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils, session as session_utils
from frontend.components.metric_card import metric_card


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    st.title("🎛️ Admin Dashboard")
    st.caption("Human Support Agent Console")
    st.markdown("---")

    stats = api.admin_dashboard(token)
    if not stats:
        st.error("Could not load dashboard statistics.")
        return

    # Row 1: Main metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("Total Incidents", str(stats.get("total", 0)), color="#3b82d4")
    with col2:
        metric_card("Resolved", str(stats.get("resolved", 0)), color="#22c55e")
    with col3:
        metric_card("Escalated", str(stats.get("escalated", 0)), color="#ef4444")
    with col4:
        metric_card("In Progress", str(stats.get("in_progress", 0)), color="#f59e0b")

    st.markdown("")

    # Row 2: Resolution levels
    col5, col6, col7, col8 = st.columns(4)
    with col5:
        metric_card("L1 Resolved", str(stats.get("l1_resolved", 0)), color="#3b82d4")
    with col6:
        metric_card("L2 Resolved", str(stats.get("l2_resolved", 0)), color="#7c5cd8")
    with col7:
        metric_card("L3 Resolved", str(stats.get("l3_resolved", 0)), color="#f59e0b")
    with col8:
        metric_card("Human Handoff", str(stats.get("human_handoff", 0)), color="#ef4444")

    st.markdown("")

    # Row 3: Rates
    col9, col10 = st.columns(2)
    with col9:
        metric_card("Resolution Rate", f"{stats.get('resolution_rate', 0):.1f}%", color="#22c55e")
    with col10:
        metric_card("Escalation Rate", f"{stats.get('escalation_rate', 0):.1f}%", color="#ef4444")

    st.markdown("---")

    # Quick navigation
    st.subheader("Quick Actions")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🚨 View Human Handoffs", use_container_width=True):
            session_utils.navigate("human_handoffs")
    with col2:
        if st.button("📋 All Incidents", use_container_width=True):
            session_utils.navigate("all_incidents")
    with col3:
        if st.button("📊 Analytics", use_container_width=True):
            session_utils.navigate("analytics")
