"""Taking the filament of a print off its spool."""

import logging
from typing import Any

from app.printing.application.ports import PrintedJobs
from app.printing.domain.print_costs import choose_used_grams
from app.spools.contracts import PrintSpools

log = logging.getLogger(__name__)


async def read_slicer_grams(printed_jobs: PrintedJobs, filename: str) -> float:
    """Filament weight from the gcode metadata (slicer-provided, most accurate)."""
    try:
        return await printed_jobs.read_filament_weight(filename)
    except Exception as exc:
        log.warning("recorder: metadata fetch failed for %s: %s", filename, exc)
        return 0.0


class SpoolCharging:
    def __init__(self, printed_jobs: PrintedJobs, print_spools: PrintSpools) -> None:
        self.printed_jobs = printed_jobs
        self.print_spools = print_spools

    async def read_completed_grams(self, job: dict[str, Any]) -> float | None:
        """The one metadata request of a completed print; any other print has no slicer weight to ask for."""
        if job.get("status") != "completed":
            return None
        return await read_slicer_grams(self.printed_jobs, job.get("filename", ""))

    async def charge(self, job: dict[str, Any], slicer_grams: float | None) -> None:
        job_id = job.get("job_id", "")
        if not job_id:
            return
        await self.print_spools.charge_print(job_id, choose_used_grams(job, slicer_grams))
