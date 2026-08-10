"""
Admin analytics page.
"""
import streamlit as st
from frontend.utils import api, auth as auth_utils
from frontend.components import charts as chart_comp
from frontend.components.metric_card import metric_card


def render() -> None:
    token = auth_utils.get_token()
    if not token:
        return

    st.title("📊 Analytics")
    st.caption("Incident management metrics and trends.")
    st.markdown("---")

    data = api.admin_analytics(token)
    if not data:
        st.error("Could not load analytics data.")
        return

    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("Total Incidents", str(data.get("total", 0)))
    with col2:
        metric_card("Resolution Rate", f"{data.get('resolution_rate', 0):.1f}%", color="#22c55e")
    with col3:
        metric_card("Escalation Rate", f"{data.get('escalation_rate', 0):.1f}%", color="#ef4444")
    with col4:
        avg_mins = data.get("avg_resolution_minutes")
        avg_str = f"{avg_mins:.0f} min" if avg_mins else "N/A"
        metric_card("Avg Resolution Time", avg_str, color="#f59e0b")

    st.markdown("---")

    # Charts row 1
    col1, col2 = st.columns(2)
    with col1:
        time_series = data.get("time_series", [])
        if time_series:
            chart_comp.incidents_over_time(time_series)
        else:
            st.info("No time series data yet.")

    with col2:
        by_level = data.get("by_resolution_level", {})
        # Remove empty keys
        by_level = {k: v for k, v in by_level.items() if v > 0}
        if by_level:
            chart_comp.resolution_pie(by_level)
        else:
            st.info("No resolution level data yet.")

    # Charts row 2
    col3, col4 = st.columns(2)
    with col3:
        by_status = data.get("by_status", {})
        if by_status:
            chart_comp.status_bar(by_status)
        else:
            st.info("No status data yet.")

    with col4:
        by_user = data.get("by_user", [])
        if by_user:
            chart_comp.users_bar(by_user)
        else:
            st.info("No user data yet.")
