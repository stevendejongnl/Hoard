"""Backfilling the prints that were missed, and recording the prints of a spool again."""

import asyncio
import logging
from typing import Any

from app.printing.application.cost_recording import CostRecording
from app.printing.application.ports import PrintPhotoRepository
from app.printing.application.spool_charging import SpoolCharging
from app.printing.domain.cost_lookup import index_costs_by_file_and_minute
from app.printing.domain.reconciliation import is_lacking_cost_data, read_end_times_by_job

log = logging.getLogger(__name__)


class HistoryReconciler:
    def __init__(self, recording: CostRecording, charging: SpoolCharging, print_photos: PrintPhotoRepository) -> None:
        self.recording = recording
        self.charging = charging
        self.print_photos = print_photos
        self.print_jobs = recording.print_jobs
        self.print_spools = recording.print_spools

    async def startup_reconcile(self, lookback: int = 1000) -> None:
        """On startup, scan ALL print history and restore costs for any prints missing InfluxDB entries.

        Uses the cumulative energy sensor (long-term statistics) for historical accuracy.
        Runs concurrently (max 5 at a time) so a full backfill of 800+ prints takes a few minutes.
        """
        every_job = await self.fetch_jobs(lookback)
        await self.charge_missed_prints(every_job)
        jobs = [job for job in every_job if job.get("status") == "completed"]
        if not jobs:
            return

        costs = index_costs_by_file_and_minute(await self.recording.ledger.query_history(limit=lookback * 2))
        missing = await self.find_jobs_missing_cost_data(jobs, costs)

        # Bulk-store end_time for all historical prints so cleanup can detect stale photos
        await self.print_jobs.bulk_set_print_end_times(read_end_times_by_job(jobs))
        await self.remove_stale_webcam_photos()

        if not missing:
            log.info("reconcile: all %d prints have cost data — nothing to do", len(jobs))
            return
        log.info("reconcile: %d/%d prints missing cost data — starting backfill", len(missing), len(jobs))
        await self.backfill(missing)

    async def charge_missed_prints(self, jobs: list[dict]) -> None:
        """Prints that ended while Hoard was away still have to come off their spool."""
        if not jobs:
            return
        awaiting = await self.print_spools.list_jobs_awaiting_charge()
        for job in jobs:
            if job.get("job_id") in awaiting and job.get("status") != "in_progress":
                await self.charging.charge(job, await self.charging.read_completed_grams(job))

    async def fetch_jobs(self, lookback: int) -> list[dict]:
        try:
            return await self.recording.printed_jobs.list_jobs(lookback)
        except Exception as exc:
            log.warning("reconcile: failed to fetch Moonraker history: %s", exc)
            return []

    async def find_jobs_missing_cost_data(self, jobs: list[dict], costs: dict) -> list[dict]:
        # Spool assignments let us detect zero-filament-cost issues
        print_spools = await self.print_spools.links_by_job()
        spools_by_id = await self.print_spools.spools_by_id()
        return [job for job in jobs if is_lacking_cost_data(job, costs, print_spools, spools_by_id)]

    async def remove_stale_webcam_photos(self) -> None:
        """Remove webcam photos taken during previous reconcile runs (captured long after print ended)."""
        deleted = await self.print_photos.cleanup_stale_webcam_photos(grace_s=3600)
        if deleted:
            log.info("reconcile: removed %d stale webcam photo(s) from previous reconcile runs", deleted)

    async def backfill(self, missing: list[dict]) -> None:
        semaphore = asyncio.Semaphore(5)
        outcome = {"restored": 0, "errors": 0}
        await asyncio.gather(*[self.restore_one(job, semaphore, outcome) for job in missing])
        log.info(
            "reconcile: complete — %d restored, %d errors (out of %d missing)",
            outcome["restored"],
            outcome["errors"],
            len(missing),
        )

    async def restore_one(self, job: dict, semaphore: asyncio.Semaphore, outcome: dict[str, int]) -> None:
        async with semaphore:
            try:
                await self.recording.record_print(job, skip_settle=True)
                outcome["restored"] += 1
            except Exception as exc:
                log.warning("reconcile: failed %s: %s", job.get("job_id"), exc)
                outcome["errors"] += 1

    async def recalculate_spool_prints(self, spool_id: int) -> None:
        """Recalculate InfluxDB cost entries for all prints using a specific spool.

        Triggered when a spool's cost_per_gram is updated.
        """
        await self.print_spools.recalculate_spool_prints(spool_id, self.recalculate_one)

    async def recalculate_one(self, job_id: str) -> bool:
        """Record the print again with the price of its spool; False when that could not be done."""
        try:
            job: dict[str, Any] = await self.recording.printed_jobs.read_job(job_id)
            if not job:
                return False
            await self.recording.record_print(job, skip_settle=True)
        except Exception as exc:
            log.warning("spool recalc: failed %s: %s", job_id, exc)
            return False
        return True

    async def periodic_reconcile(self, interval_s: int = 300) -> None:
        """Run a quick reconcile every N seconds covering the last 20 prints.

        Catches prints whose costs were missed due to WS disconnect at print-end time.
        Runs forever in the background; errors are logged and retried next interval.
        """
        await self.recording.sleep(60)  # give startup_reconcile time to finish first
        while True:
            try:
                await self.startup_reconcile(lookback=20)
            except Exception as exc:
                log.warning("periodic_reconcile error: %s", exc)
            await self.recording.sleep(interval_s)
