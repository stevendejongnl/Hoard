"""The spool side of a print: the loaded spool at the start, the charge at the end, the link and the recalculation."""

import asyncio
import logging
from typing import Any

from app.shared.application.ports import Cache
from app.spools.application.ports import SPOOL_LIST_KEY, PrintRecalculator, SpoolRepository

log = logging.getLogger(__name__)

RECALCULATIONS_AT_ONCE = 3


class PrintSpools:
    def __init__(self, repository: SpoolRepository, cache: Cache) -> None:
        self.repository = repository
        self.cache = cache

    async def note_print_start(self, job_id: str) -> None:
        """Keep the spool that is loaded now with the print, so a later swap does not rebook it."""
        loaded = await self.repository.get_active_spool()
        await self.repository.note_print_start(job_id, loaded["id"] if loaded else None)

    async def charge_print(self, job_id: str, grams: float) -> None:
        if await self.repository.charge_print(job_id, grams):
            await self.cache.invalidate(SPOOL_LIST_KEY)

    async def link_print(self, job_id: str, spool_id: int | None, grams: float) -> None:
        await self.repository.link_print_spool(job_id, spool_id, grams)

    async def spool_of(self, job_id: str) -> dict[str, Any] | None:
        """The spool the print is linked to; a print without a link was printed from the loaded one."""
        link = await self.repository.get_print_spool(job_id)
        if link is None:
            return await self.repository.get_active_spool()
        return await self.repository.get_spool(link["spool_id"])

    async def list_jobs_awaiting_charge(self) -> set[str]:
        return await self.repository.list_jobs_awaiting_charge()

    async def links_by_job(self) -> dict[str, dict[str, Any]]:
        return {link["job_id"]: link for link in await self.repository.list_print_spools()}

    async def spools_by_id(self) -> dict[int, dict[str, Any]]:
        return {spool["id"]: spool for spool in await self.repository.list_spools()}

    async def recalculate_spool_prints(self, spool_id: int, recalculate_one: PrintRecalculator) -> int:
        """Run the recalculation for every print of the spool, a few at once; give how many it could redo."""
        try:
            return await self.recalculate_all(spool_id, recalculate_one)
        except Exception as exc:
            log.warning("spool cost update failed: %s", exc)
            return 0

    async def recalculate_all(self, spool_id: int, recalculate_one: PrintRecalculator) -> int:
        links = await self.repository.list_print_spools()
        job_ids = [link["job_id"] for link in links if link.get("spool_id") == spool_id]
        if not job_ids:
            return 0
        log.info("spool cost update: recalculating %d prints for spool %d", len(job_ids), spool_id)
        gate = asyncio.Semaphore(RECALCULATIONS_AT_ONCE)

        async def redo(job_id: str) -> bool:
            async with gate:
                return await recalculate_one(job_id)

        outcomes = await asyncio.gather(*[redo(job_id) for job_id in job_ids])
        log.info("spool cost update: recalculated %d/%d prints", sum(outcomes), len(job_ids))
        return sum(outcomes)
