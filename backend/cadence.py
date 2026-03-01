import math
import time
from statistics import median

from contacts import build_handle_groups
from queries import active_contacts_alltime, received_timestamps_multi
from models import GapAlert


def detect_gaps() -> list[GapAlert]:
    raw_contacts = active_contacts_alltime()
    groups = build_handle_groups(raw_contacts)
    alerts: list[GapAlert] = []

    now = time.time()

    for group in groups:
        # Merge across all handles for the same person
        all_handle_ids = [h["handle_id"] for h in group]
        total_msg_count = sum(h["msg_count"] for h in group)
        primary = max(group, key=lambda h: h["msg_count"])

        timestamps = received_timestamps_multi(all_handle_ids, limit=500)
        if len(timestamps) < 3:
            continue

        # timestamps are in descending order from query, sort ascending
        timestamps.sort()

        # Cluster messages into conversation bursts: messages within 1 day
        # of each other belong to the same burst. Use the last timestamp per
        # burst. This avoids treating rapid back-and-forth within a multi-day
        # conversation as separate sessions.
        SESSION_GAP = 86400  # 1 day
        sessions: list[float] = [timestamps[0]]
        for t in timestamps[1:]:
            if t - sessions[-1] > SESSION_GAP:
                sessions.append(t)
            else:
                sessions[-1] = t  # extend session to latest message

        if len(sessions) < 3:
            continue

        # Compute inter-session intervals in days
        intervals = [
            (sessions[i + 1] - sessions[i]) / 86400
            for i in range(len(sessions) - 1)
        ]

        med = median(intervals)
        if med <= 0:
            continue

        current_gap_days = (now - sessions[-1]) / 86400

        # Require a meaningful relationship: at least 4 conversation sessions
        # spread over at least 60 days
        relationship_days = (sessions[-1] - sessions[0]) / 86400
        if len(sessions) < 4 or relationship_days < 60:
            continue

        if current_gap_days > 2 * med and current_gap_days > 2:
            gap_ratio = current_gap_days / med
            msg_count = total_msg_count

            # Weighted priority score:
            # - gap_ratio: how overdue (capped to prevent ancient contacts
            #   from dominating)
            # - msg_count: total messages — high-volume friends rank higher
            # - recency: exponential decay — contacts silent >1yr fade fast
            capped_ratio = min(gap_ratio, 20.0)
            recency_weight = math.exp(-max(0, current_gap_days - 60) / 180)
            priority = capped_ratio * math.log2(max(msg_count, 2)) * recency_weight

            alerts.append(
                GapAlert(
                    handle_id=primary["handle_id"],
                    phone_or_email=primary["phone_or_email"],
                    median_interval_days=round(med, 2),
                    current_gap_days=round(current_gap_days, 2),
                    gap_ratio=round(gap_ratio, 2),
                    priority=round(priority, 2),
                )
            )

    alerts.sort(key=lambda a: a.priority, reverse=True)
    return alerts
