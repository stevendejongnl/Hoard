"""The detail of one print, and the update of its notes and settings."""

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.printing.application.ports import CostLedger, PrintHistorySource, PrintJobRepository, PrintPhotoRepository
from app.printing.domain.print_job import collect_print_changes
from app.printing.domain.print_record import COST_FIELDS, describe_job, describe_print_project
from app.projects.contracts import ProjectRepository
from app.shared.application.ports import Cache
from app.spools.contracts import SpoolRepository, describe_print_spool

log = logging.getLogger(__name__)

GcodeMetaFunction = Callable[[str], Awaitable[dict[str, Any]]]


class PrintDetails:
    def __init__(
        self,
        history: PrintHistorySource,
        ledger: CostLedger,
        print_jobs: PrintJobRepository,
        print_photos: PrintPhotoRepository,
        spools: SpoolRepository,
        projects: ProjectRepository,
        read_gcode_meta: GcodeMetaFunction,
        cache: Cache,
    ) -> None:
        self.history = history
        self.ledger = ledger
        self.print_jobs = print_jobs
        self.print_photos = print_photos
        self.spools = spools
        self.projects = projects
        self.read_gcode_meta = read_gcode_meta
        self.cache = cache

    async def describe(self, job_id: str) -> dict[str, Any]:
        async def fetch_detail() -> dict[str, Any]:
            return await self.build_detail(job_id)

        return await self.cache.get_or_set(f"print:{job_id}", fetch_detail, ttl=3600)

    async def update(self, job_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        changes = collect_print_changes(fields)
        result = await self.print_jobs.update_print_job(job_id, changes)
        if changes:
            await self.cache.invalidate(f"print:{job_id}")
        return result

    async def build_detail(self, job_id: str) -> dict[str, Any]:
        job_row = await self.print_jobs.get_or_create_print_job(job_id)
        job = await self.read_job(job_id)
        await self.load_gcode_meta_once(job, job_id, job_row)
        stats = await self.read_job_stats(job, job_id)
        photos = await self.print_photos.list_print_photos(job_id)
        project = await self.projects.get_project_for_job(job_id)
        return {
            **stats,
            **job_row,
            "photos": photos,
            "project": describe_print_project(project) if project else None,
        }

    async def read_job(self, job_id: str) -> dict[str, Any]:
        """The job of Moonraker; a printer that cannot be reached has no job."""
        try:
            return (await self.history.get("/server/history/job", uid=job_id)).get("job", {})
        except Exception as exc:
            log.warning("prints: failed to fetch moonraker job %s: %s", job_id, exc)
            return {}

    async def read_job_stats(self, job: dict[str, Any], job_id: str) -> dict[str, Any]:
        """Stats for a single job from its Moonraker job + InfluxDB + SQLite."""
        record = describe_job(job_id, job)
        end_timestamp = job.get("end_time", 0) or 0
        if end_timestamp and record["filename"]:
            cost = await self.ledger.query_by_end_time(record["filename"], end_timestamp)
            for field in COST_FIELDS:
                record[field] = cost.get(field) if cost else None
        print_spool = await self.spools.get_print_spool(job_id)
        if print_spool:
            record["spool"] = describe_print_spool(print_spool)
        return record

    async def load_gcode_meta_once(self, job: dict[str, Any], job_id: str, job_row: dict[str, Any]) -> None:
        """Read the gcode metadata of a print once and keep it with the print."""
        if job_row.get("gcode_meta"):
            return
        filename = job.get("filename", "")
        if not filename:
            return
        try:
            gcode_meta = await self.read_gcode_meta(filename)
            if gcode_meta is not None:
                await self.print_jobs.update_print_job(job_id, {"gcode_meta": json.dumps(gcode_meta)})
                job_row["gcode_meta"] = gcode_meta
        except Exception as exc:
            log.debug("prints: lazy gcode_meta failed for %s: %s", job_id, exc)
