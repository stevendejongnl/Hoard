"""Noticing the start and the end of a print."""

import logging
from typing import Any

from app.printing.application.cost_recording import CostRecording
from app.printing.application.spool_charging import SpoolCharging

log = logging.getLogger(__name__)


class PrintRecorder:
    def __init__(self, recording: CostRecording, charging: SpoolCharging) -> None:
        self.recording = recording
        self.charging = charging

    async def note_print_start(self, job: dict[str, Any]) -> None:
        """Keep the spool that is loaded now with the print, so a later swap does not rebook it."""
        job_id = job.get("job_id", "")
        if not job_id:
            return
        await self.charging.print_spools.note_print_start(job_id)

    async def finish_print(self, job: dict[str, Any]) -> None:
        """Take the filament off the spool, however the print ended, and record the cost of a completed one."""
        await self.note_print_start(job)  # a print whose start was missed gets the loaded spool
        slicer_grams = await self.charging.read_completed_grams(job)
        try:
            await self.charging.charge(job, slicer_grams)
        except Exception:
            log.exception("recorder: charging the spool failed for %s", job.get("job_id"))
        if job.get("status") == "completed":
            await self.recording.record_print(job, filament_grams=slicer_grams)
