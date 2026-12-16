"""Writing the costs of a print again from the energy history, also when it has no spool."""

import logging
from datetime import UTC, datetime
from typing import Any

from app.printing.application.cost_booking import CostSources, invalidate_print, measure_electricity, write_costs
from app.printing.application.ports import PrintCache
from app.printing.domain.cost_window import read_job_window
from app.printing.domain.print_errors import JobNotFoundError, JobTimesMissingError
from app.spools.contracts import SpoolRepository, grams_of_job

log = logging.getLogger(__name__)


class CostRestore:
    def __init__(self, sources: CostSources, spools: SpoolRepository, cache: PrintCache) -> None:
        self.sources = sources
        self.spools = spools
        self.cache = cache

    async def restore(self, job_id: str) -> dict[str, Any]:
        """Returns the costs that were written."""
        job = await self.sources.read_job(job_id)
        if not job:
            raise JobNotFoundError
        if not (job.get("start_time", 0) and job.get("end_time", 0)):
            raise JobTimesMissingError
        duration_s: float = job.get("print_duration", 0)
        start, end = read_job_window(job, duration_s, datetime.now(UTC))
        usage = await measure_electricity(self.sources.energy, start, end, duration_s)
        spool_id, material, cost_per_gram = await self.read_spool_pricing(job_id)
        costs = await write_costs(
            self.sources.ledger,
            end=end,
            filename=job.get("filename", ""),
            job_id=job_id,
            spool_id=spool_id,
            material=material,
            duration_s=duration_s,
            filament_g=grams_of_job(job),
            usage=usage,
            cost_per_gram=cost_per_gram,
        )
        await invalidate_print(self.cache, job_id)
        log.info(
            "restore: %s cost=€%.4f (%.1fkWh @ €%.4f/kWh)",
            job_id,
            costs["cost_total"],
            usage.energy_kwh,
            usage.avg_eur_per_kwh,
        )
        return costs

    async def read_spool_pricing(self, job_id: str) -> tuple[int | None, str | None, float]:
        """Spool id, material and cost per gram of the spool of a print; no spool costs nothing."""
        existing = await self.spools.get_print_spool(job_id)
        spool_id = existing["spool_id"] if existing else None
        if not spool_id:
            return None, None, 0.0
        spool = await self.spools.get_spool(spool_id)
        if not spool:
            return spool_id, None, 0.0
        return spool_id, spool["material"], spool["cost_per_gram"]
