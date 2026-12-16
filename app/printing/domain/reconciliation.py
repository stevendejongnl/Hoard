"""Which prints of the history of the printer still lack their cost data."""

from typing import Any

from app.printing.domain.cost_lookup import CostIndex, find_earliest_cost
from app.spools.contracts import grams_of_job


def read_recorded_filament_grams(cost: dict[str, Any], job: dict[str, Any]) -> float:
    """Grams from the cost record, or from the Moonraker filament length when the record has none."""
    grams = float(cost.get("filament_g") or 0)
    if grams > 0.1:
        return grams
    return grams_of_job(job)


def read_end_times_by_job(jobs: list[dict[str, Any]]) -> dict[str, int]:
    return {job["job_id"]: int(job["end_time"]) for job in jobs if job.get("job_id") and job.get("end_time")}


def is_lacking_cost_data(job: dict[str, Any], costs: CostIndex, print_spools: dict, spools_by_id: dict) -> bool:
    filename = job.get("filename", "")
    end_timestamp = float(job.get("end_time") or 0)
    if not job.get("job_id") or not filename or not end_timestamp or not job.get("start_time"):
        return False
    cost = find_earliest_cost(costs, filename, int(end_timestamp) // 60)
    if not cost:
        return True
    # Also fix if filament cost is zero but a priced spool is assigned
    if float(cost.get("cost_filament") or 0) != 0:
        return False
    if read_recorded_filament_grams(cost, job) <= 0.1:
        return False
    spool_id = (print_spools.get(job["job_id"]) or {}).get("spool_id")
    spool = spools_by_id.get(spool_id) if spool_id else None
    if not spool:
        return False
    return float(spool.get("cost_per_gram") or 0) > 0
