"""One page of the print history: the completed jobs of the printer with their costs, spool, project and detail."""

from typing import Any

from app.printing.application.ports import CostLedger, PrintDetailCounts, PrintHistorySource
from app.printing.domain.cost_lookup import CostIndex, find_cost, index_costs_by_file_and_minute
from app.printing.domain.cost_window import find_cost_window
from app.printing.domain.print_errors import HistoryUnreachableError
from app.printing.domain.print_record import (
    NO_DETAIL,
    apply_cost,
    apply_detail_counts,
    describe_history_record,
    describe_print_project,
)
from app.projects.contracts import ProjectRepository
from app.shared.application.ports import Cache
from app.spools.contracts import SpoolRepository, describe_print_spool


class HistoryPage:
    def __init__(
        self,
        history: PrintHistorySource,
        ledger: CostLedger,
        detail_counts: PrintDetailCounts,
        spools: SpoolRepository,
        projects: ProjectRepository,
        cache: Cache,
    ) -> None:
        self.history = history
        self.ledger = ledger
        self.detail_counts = detail_counts
        self.spools = spools
        self.projects = projects
        self.cache = cache

    async def list_page(self, limit: int, offset: int) -> dict[str, Any]:
        ttl = 60 if offset == 0 else 86400

        async def fetch_page() -> dict[str, Any]:
            return await self.build_page(limit, offset)

        return await self.cache.get_or_set(f"history:{limit}:{offset}", fetch_page, ttl=ttl)

    async def build_page(self, limit: int, offset: int) -> dict[str, Any]:
        jobs = await self.fetch_jobs(limit, offset)
        total = await self.fetch_total(offset, jobs)
        completed = [job for job in jobs if job.get("status") == "completed"]
        records = [describe_history_record(job) for job in completed]
        costs = index_costs_by_file_and_minute(await self.fetch_costs(jobs))
        for record, job in zip(records, completed, strict=True):
            await self.attach_relations(record, costs, job.get("end_time", 0) or 0)
        await self.attach_detail_counts(records)
        return {"records": records, "total": total, "limit": limit, "offset": offset}

    async def fetch_jobs(self, limit: int, offset: int) -> list[dict[str, Any]]:
        try:
            result = await self.history.get("/server/history/list", limit=limit, start=offset, order="desc")
        except Exception as exc:
            raise HistoryUnreachableError from exc
        return result.get("jobs", [])

    async def fetch_total(self, offset: int, jobs: list[dict[str, Any]]) -> int:
        try:
            totals = await self.history.get("/server/history/totals")
            return int(totals.get("job_totals", {}).get("total_jobs", 0))
        except Exception:
            return offset + len(jobs)

    async def fetch_costs(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        window = find_cost_window(jobs)
        if window is None:
            return []
        return await self.ledger.query_history_between(*window)

    async def attach_relations(self, record: dict[str, Any], costs: CostIndex, end_timestamp: int) -> None:
        cost = find_cost(costs, record["filename"], int(end_timestamp) // 60)
        if cost:
            apply_cost(record, cost)
        print_spool = await self.spools.get_print_spool(record["job_id"])
        if print_spool:
            record["spool"] = describe_print_spool(print_spool)
        project = await self.projects.get_project_for_job(record["job_id"])
        if project:
            record["project"] = describe_print_project(project)

    async def attach_detail_counts(self, records: list[dict[str, Any]]) -> None:
        detail_counts = await self.detail_counts.get_print_detail_counts([record["job_id"] for record in records])
        for record in records:
            apply_detail_counts(record, detail_counts.get(record["job_id"], NO_DETAIL))
