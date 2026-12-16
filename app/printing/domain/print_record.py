"""How a job of the printer is shown: as a line of the history and as the detail of one print."""

from datetime import UTC, datetime
from typing import Any

from app.spools.contracts import grams_of_job, grams_of_length

COST_FIELDS = ("avg_watts", "avg_eur_per_kwh", "cost_electricity", "cost_filament", "cost_total")
NO_DETAIL: dict[str, Any] = {"has_detail": False, "photo_count": 0}


def describe_end_time(end_timestamp: float) -> str | None:
    if not end_timestamp:
        return None
    return datetime.fromtimestamp(end_timestamp, tz=UTC).isoformat().replace("+00:00", "Z")


def describe_history_record(job: dict[str, Any]) -> dict[str, Any]:
    filament_mm = job.get("filament_used", 0) or 0
    filament_g = grams_of_length(filament_mm)
    return {
        "job_id": job.get("job_id", ""),
        "filename": job.get("filename", ""),
        "time": describe_end_time(job.get("end_time", 0) or 0),
        "duration_s": job.get("print_duration", 0),
        "filament_g": filament_g,
        "status": job.get("status", ""),
        # cost fields — filled from InfluxDB if available
        **dict.fromkeys(COST_FIELDS),
        "spool": None,
        "_source": "moonraker",
    }


def describe_job(job_id: str, job: dict[str, Any]) -> dict[str, Any]:
    return {
        "job_id": job_id,
        "filename": job.get("filename", ""),
        "status": job.get("status", ""),
        "time": describe_end_time(job.get("end_time", 0) or 0),
        "duration_s": job.get("print_duration", 0),
        "filament_g": grams_of_job(job),
        **dict.fromkeys(COST_FIELDS),
        "spool": None,
    }


def apply_cost(record: dict[str, Any], cost: dict[str, Any]) -> None:
    for field in COST_FIELDS:
        record[field] = cost.get(field)
    record["_source"] = "influx"


def apply_detail_counts(record: dict[str, Any], counts: dict[str, Any]) -> None:
    record["has_detail"] = counts["has_detail"]
    record["photo_count"] = counts["photo_count"]


def describe_print_project(project: dict[str, Any]) -> dict[str, Any]:
    return {"id": project["id"], "name": project["name"]}
