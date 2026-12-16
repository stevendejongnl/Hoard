"""Recording what one finished print cost, in the database and in the cost ledger."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ports import EnergyReadingsPort
from app.printing.application.cost_booking import invalidate_print, measure_electricity
from app.printing.application.ports import (
    GcodeMetaExtractor,
    PrintedJobs,
    PrintJobRepository,
    RecordedCosts,
    TaskStarter,
    UtcNow,
)
from app.printing.application.spool_charging import read_slicer_grams
from app.printing.application.webcam_snapshot import SnapshotTaker
from app.printing.domain.print_costs import PrintCosts, calculate_print_costs, read_print_window
from app.projects.contracts import ProjectRepository
from app.shared.application.ports import Cache, EventPublisher, Sleep
from app.spools.contracts import PrintSpools

log = logging.getLogger(__name__)


# Delay before querying HA history — gives power sensors time to settle
HA_SETTLE_DELAY = 30


@dataclass(frozen=True)
class CostRecording:
    printed_jobs: PrintedJobs
    energy: EnergyReadingsPort
    ledger: RecordedCosts
    events: EventPublisher
    print_jobs: PrintJobRepository
    print_spools: PrintSpools
    projects: ProjectRepository
    cache: Cache
    snapshots: SnapshotTaker
    extract_gcode_meta: GcodeMetaExtractor
    sleep: Sleep
    start_task: TaskStarter
    now: UtcNow
    recording: set[str]

    async def record_print(
        self, job: dict[str, Any], skip_settle: bool = False, filament_grams: float | None = None
    ) -> None:
        job_id: str = job.get("job_id", "")
        filename: str = job.get("filename", "")
        if not job_id or not filename:
            log.warning("recorder: missing job_id or filename, skipping")
            return
        if job_id in self.recording:
            log.info("recorder: %s is being recorded already, skipping", job_id)
            return
        self.recording.add(job_id)
        try:
            await self.record_checked_print(job, skip_settle, filament_grams)
        finally:
            self.recording.discard(job_id)

    async def record_checked_print(self, job: dict[str, Any], skip_settle: bool, filament_grams: float | None) -> None:
        job_id, filename = job["job_id"], job["filename"]
        await self.wait_for_sensors(filename, skip_settle)
        start, end = read_print_window(job, self.now())
        costs = await self.calculate_costs(job, start, end, filament_grams)

        # The database first: its writes can be repeated, and the influx entry is what tells reconcile a print is done
        await self.store_in_database(job, costs)
        if not await self.write_to_ledger(job, end, costs):
            return

        await self.store_gcode_meta(job_id, filename)
        await self.events.broadcast("history_updated", {"job_id": job_id, "filename": filename})

        # Best-effort webcam snapshot — only for real-time completions, not reconcile backfill
        if not skip_settle:
            self.start_task(self.snapshots.take_webcam_snapshot(job_id))

    async def wait_for_sensors(self, filename: str, skip_settle: bool) -> None:
        if skip_settle:
            log.info("recorder: restoring historical costs for %s", filename)
            return
        log.info("recorder: print finished %s, waiting %ds for HA sensors to settle", filename, HA_SETTLE_DELAY)
        await self.sleep(HA_SETTLE_DELAY)

    async def calculate_costs(
        self, job: dict[str, Any], start: datetime, end: datetime, known_grams: float | None
    ) -> PrintCosts:
        duration_seconds = (end - start).total_seconds()
        filament_grams = known_grams
        if filament_grams is None:
            filament_grams = await read_slicer_grams(self.printed_jobs, job["filename"])
        usage = await measure_electricity(self.energy, start, end, duration_seconds)
        spool = await self.print_spools.spool_of(job["job_id"])
        return calculate_print_costs(duration_seconds, filament_grams, usage, spool)

    async def store_in_database(self, job: dict[str, Any], costs: PrintCosts) -> None:
        job_id: str = job["job_id"]
        end_timestamp: float = job.get("end_time", 0)
        await invalidate_print(self.cache, job_id)
        await self.print_spools.link_print(job_id, costs.spool_id, costs.filament_grams)
        # Keep project_prints stats in sync so projects auto-update without manual refresh
        await self.projects.refresh_project_prints_stats(
            job_id, costs.duration_seconds, costs.filament_grams, costs.total
        )
        # Store end_time so we can detect stale webcam photos from reconcile runs
        if end_timestamp:
            await self.print_jobs.set_print_end_time(job_id, int(end_timestamp))

    async def write_to_ledger(self, job: dict[str, Any], end: datetime, costs: PrintCosts) -> bool:
        filename: str = job["filename"]
        try:
            await self.ledger.write_print_job(
                timestamp=end,
                filename=filename,
                spool_id=costs.spool_id,
                material=costs.material,
                duration_s=costs.duration_seconds,
                filament_g=costs.filament_grams,
                avg_watts=costs.average_watts,
                avg_eur_per_kwh=costs.average_price,
                cost_electricity=costs.electricity,
                cost_filament=costs.filament,
                cost_total=costs.total,
                job_id=job["job_id"],
            )
        except Exception as exc:
            log.error("recorder: influx write failed: %s", exc)
            return False
        log.info("recorder: wrote print_job %s cost=€%.4f", filename, costs.total)
        return True

    async def store_gcode_meta(self, job_id: str, filename: str) -> None:
        """Extract and store gcode metadata while the file is still on the printer."""
        try:
            gcode_meta = await self.extract_gcode_meta(filename)
            if gcode_meta is None:
                return
            await self.print_jobs.update_print_job(job_id, {"gcode_meta": json.dumps(gcode_meta)})
            log.info("recorder: stored gcode_meta for %s (%d fields)", filename, len(gcode_meta))
        except Exception as exc:
            log.warning("recorder: gcode_meta extraction failed for %s: %s", filename, exc)
