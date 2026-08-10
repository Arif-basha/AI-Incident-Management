"""
Analytics service: computes metrics and time-series data for the admin dashboard.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List

from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from backend.database.models import Incident, User
from backend.database.repository import get_dashboard_stats

logger = logging.getLogger(__name__)


def get_admin_analytics(db: Session) -> Dict[str, Any]:
    """Return comprehensive analytics data."""
    stats = get_dashboard_stats(db)

    # Incidents over last 30 days (daily)
    now = datetime.now(timezone.utc)
    time_series = []
    for i in range(29, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count = (
            db.query(func.count(Incident.id))
            .filter(Incident.created_at >= day_start, Incident.created_at < day_end)
            .scalar() or 0
        )
        time_series.append({"date": day_start.strftime("%Y-%m-%d"), "count": count})

    # Incidents by resolution level
    by_level = {}
    for level in ["L1", "L2", "L3", "HUMAN_HANDOFF", ""]:
        cnt = (
            db.query(func.count(Incident.id))
            .filter(Incident.resolution_level == level)
            .scalar() or 0
        )
        label = level if level else "In Progress"
        by_level[label] = cnt

    # Incidents by status
    by_status = {
        "RESOLVED": stats["resolved"],
        "ESCALATED": stats["escalated"],
        "IN_PROGRESS": stats["in_progress"],
    }

    # Incidents per user (top 10)
    user_counts = (
        db.query(User.username, func.count(Incident.id).label("cnt"))
        .join(Incident, Incident.user_id == User.id)
        .group_by(User.id)
        .order_by(desc("cnt"))
        .limit(10)
        .all()
    )
    by_user = [{"username": r[0], "count": r[1]} for r in user_counts]

    # Average resolution time (for resolved incidents)
    resolved_incidents = (
        db.query(Incident.created_at, Incident.updated_at)
        .filter(Incident.status == "RESOLVED")
        .all()
    )
    avg_resolution_minutes = None
    if resolved_incidents:
        durations = []
        for created, updated in resolved_incidents:
            if created and updated:
                # Handle both naive and aware datetimes
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if updated.tzinfo is None:
                    updated = updated.replace(tzinfo=timezone.utc)
                delta = (updated - created).total_seconds() / 60
                if delta >= 0:
                    durations.append(delta)
        if durations:
            avg_resolution_minutes = round(sum(durations) / len(durations), 1)

    return {
        **stats,
        "time_series": time_series,
        "by_resolution_level": by_level,
        "by_status": by_status,
        "by_user": by_user,
        "avg_resolution_minutes": avg_resolution_minutes,
    }
