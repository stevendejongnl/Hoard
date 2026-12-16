"""Booking a print on a spool, and recalculating the costs on the spool it already has."""

import logging

from app.printing.application.cost_booking import CostSources, invalidate_print, recalculate_costs
from app.printing.application.ports import PrintCache
from app.printing.domain.print_errors import CostsNotRecalculatedError, NoSpoolAssignedError, SpoolNotFoundError
from app.projects.contracts import ProjectRepository
from app.spools.contracts import SpoolRepository

log = logging.getLogger(__name__)


class SpoolAssignment:
    def __init__(
        self, sources: CostSources, spools: SpoolRepository, projects: ProjectRepository, cache: PrintCache
    ) -> None:
        self.sources = sources
        self.spools = spools
        self.projects = projects
        self.cache = cache

    async def assign(self, job_id: str, spool_id: int) -> bool:
        """Link the spool and book the costs; False when the costs could not be recalculated."""
        return await self.book_on_spool(job_id, spool_id, keep_electricity=True)

    async def recalculate(self, job_id: str) -> int:
        """Recalculate the costs on the assigned spool; returns the id of that spool."""
        existing = await self.spools.get_print_spool(job_id)
        if not existing or not existing.get("spool_id"):
            raise NoSpoolAssignedError
        if not await self.book_on_spool(job_id, existing["spool_id"], keep_electricity=False):
            raise CostsNotRecalculatedError
        return existing["spool_id"]

    async def book_on_spool(self, job_id: str, spool_id: int, keep_electricity: bool) -> bool:
        spool = await self.spools.get_spool(spool_id)
        if not spool:
            raise SpoolNotFoundError
        existing = await self.spools.get_print_spool(job_id)
        filament_g = existing["filament_used_g"] if existing else 0
        await self.spools.link_print_spool(job_id, spool_id, filament_g)
        costs_booked = True
        try:
            totals = await recalculate_costs(self.sources, self.spools, job_id, spool, filament_g, keep_electricity)
            await self.projects.refresh_project_prints_stats(job_id, *totals)
        except Exception as exc:
            log.error("assign_spool cost recalc failed for %s: %s", job_id, exc)
            costs_booked = False
        await self.cache.invalidate("spools:list")
        await invalidate_print(self.cache, job_id)
        return costs_booked
