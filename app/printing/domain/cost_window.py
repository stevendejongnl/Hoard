"""The periods in which the costs of prints are looked up and measured."""

from datetime import UTC, datetime, timedelta
from typing import Any

COST_WINDOW_MARGIN = timedelta(minutes=6)


def find_cost_window(jobs: list[dict[str, Any]]) -> tuple[datetime, datetime] | None:
    """The period in which the cost records of these jobs lie: from the first to the last end time, plus a margin."""
    end_times = [job["end_time"] for job in jobs if job.get("status") == "completed" and job.get("end_time")]
    if not end_times:
        return None
    first = datetime.fromtimestamp(min(end_times), UTC)
    last = datetime.fromtimestamp(max(end_times), UTC)
    return first - COST_WINDOW_MARGIN, last + COST_WINDOW_MARGIN


def read_job_window(job: dict[str, Any], duration_s: float, now: datetime) -> tuple[datetime, datetime]:
    """Start and end of a job; a job without both timestamps ends now and started `duration_s` ago."""
    start_timestamp = job.get("start_time", 0)
    end_timestamp = job.get("end_time", 0)
    if start_timestamp and end_timestamp:
        return datetime.fromtimestamp(start_timestamp, tz=UTC), datetime.fromtimestamp(end_timestamp, tz=UTC)
    return now - timedelta(seconds=duration_s or 3600), now
