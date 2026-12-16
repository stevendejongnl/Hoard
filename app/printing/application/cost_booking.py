"""Measuring the electricity of a print and writing its costs to the cost ledger."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.ports import EnergyReadingsPort
from app.printing.application.ports import CostLedger, PrintHistorySource
from app.printing.domain.cost_window import read_job_window
from app.printing.domain.electricity import ElectricityUsage, price_costs, read_recorded_usage
from app.shared.application.ports import Cache
from app.spools.contracts import SpoolRepository, grams_of_job

FALLBACK_HOURS = 27


@dataclass(frozen=True)
class CostSources:
    """Where the job of a print, its recorded costs and the energy readings come from."""

    history: PrintHistorySource
    ledger: CostLedger
    energy: EnergyReadingsPort

    async def read_job(self, job_id: str) -> dict[str, Any]:
        return (await self.history.get("/server/history/job", uid=job_id)).get("job", {})


async def measure_average_watts(energy: EnergyReadingsPort, start: datetime, end: datetime) -> float:
    watts = await energy.avg_power_over(start, end)
    if watts >= 1:
        return watts
    return await energy.avg_power_over(end - timedelta(hours=FALLBACK_HOURS), end)


async def measure_average_price(energy: EnergyReadingsPort, start: datetime, end: datetime) -> float:
    price = await energy.avg_price_over(start, end)
    if price >= 0.001:
        return price
    return await energy.avg_price_hours(FALLBACK_HOURS)


async def measure_electricity(
    energy: EnergyReadingsPort, start: datetime, end: datetime, duration_s: float
) -> ElectricityUsage:
    """Exact energy delta first, the average of the power sensor when there is none."""
    energy_kwh = await energy.energy_used_kwh(start, end)
    if energy_kwh is not None and energy_kwh > 0:
        watts = round(energy_kwh * 1000 / (duration_s / 3600), 1) if duration_s > 0 else 0.0
    else:
        watts = await measure_average_watts(energy, start, end)
        energy_kwh = watts * (duration_s / 3600) / 1000
    price = await measure_average_price(energy, start, end)
    return ElectricityUsage(energy_kwh=energy_kwh, avg_watts=watts, avg_eur_per_kwh=price)


async def write_costs(
    ledger: CostLedger,
    *,
    end: datetime,
    filename: str,
    job_id: str,
    spool_id: int | None,
    material: str | None,
    duration_s: float,
    filament_g: float,
    usage: ElectricityUsage,
    cost_per_gram: float,
) -> dict[str, Any]:
    """Replace the InfluxDB point of a print by one with the new costs; returns the costs."""
    costs = price_costs(usage, filament_g, cost_per_gram)
    await ledger.delete_print_job(end, filename)
    await ledger.write_print_job(
        timestamp=end,
        filename=filename,
        spool_id=spool_id,
        material=material,
        duration_s=duration_s,
        filament_g=filament_g,
        job_id=job_id,
        **costs,
    )
    return costs


async def read_ledger_usage(ledger: CostLedger, job: dict[str, Any]) -> ElectricityUsage | None:
    """The electricity as it was measured before: another spool does not change what the printer drew."""
    return read_recorded_usage(await ledger.query_by_end_time(job.get("filename", ""), job.get("end_time", 0)))


async def recalculate_costs(
    sources: CostSources,
    spools: SpoolRepository,
    job_id: str,
    spool: dict[str, Any],
    filament_g: float,
    keep_electricity: bool,
) -> tuple[float, float, float]:
    """Returns the duration, the filament and the total cost of the print."""
    job = await sources.read_job(job_id)
    duration_s = job.get("print_duration", 0)
    if not filament_g:
        filament_g = grams_of_job(job)
        await spools.link_print_spool(job_id, spool["id"], filament_g)
    start, end = read_job_window(job, duration_s, datetime.now(UTC))
    usage = await read_ledger_usage(sources.ledger, job) if keep_electricity else None
    usage = usage or await measure_electricity(sources.energy, start, end, duration_s)
    costs = await write_costs(
        sources.ledger,
        end=end,
        filename=job.get("filename", job_id),
        job_id=job_id,
        spool_id=spool["id"],
        material=spool["material"],
        duration_s=duration_s,
        filament_g=filament_g,
        usage=usage,
        cost_per_gram=spool["cost_per_gram"],
    )
    return duration_s, filament_g, costs["cost_total"]


async def invalidate_print(cache: Cache, job_id: str) -> None:
    await cache.invalidate_prefix("history:")
    await cache.invalidate(f"print:{job_id}")
