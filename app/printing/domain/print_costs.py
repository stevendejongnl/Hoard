"""What a finished print cost: its duration, its filament, its electricity and the spool it came off."""

from datetime import UTC, datetime
from typing import Any, NamedTuple

from app.printing.domain.electricity import ElectricityUsage
from app.spools.contracts import grams_of_job


class PrintCosts(NamedTuple):
    duration_seconds: float
    filament_grams: float
    average_watts: float
    average_price: float
    electricity: float
    filament: float
    total: float
    spool_id: int | None
    material: str | None


def read_print_window(job: dict[str, Any], now: datetime) -> tuple[datetime, datetime]:
    """The start and the end of a print; a print without an end time ends now."""
    start_timestamp: float = job.get("start_time", 0)
    end_timestamp: float = job.get("end_time", 0)
    start = datetime.fromtimestamp(start_timestamp, tz=UTC)
    end = datetime.fromtimestamp(end_timestamp, tz=UTC) if end_timestamp else now
    return start, end


def choose_used_grams(job: dict[str, Any], slicer_grams: float | None) -> float:
    """The slicer's weight for a completed print, else the length the printer really fed."""
    if slicer_grams:
        return slicer_grams
    return grams_of_job(job)


def calculate_print_costs(
    duration_seconds: float, filament_grams: float, usage: ElectricityUsage, spool: dict[str, Any] | None
) -> PrintCosts:
    electricity = round(usage.energy_kwh * usage.avg_eur_per_kwh, 4)
    cost_per_gram = spool["cost_per_gram"] if spool else 0.0
    filament = round(filament_grams * cost_per_gram, 4)
    return PrintCosts(
        duration_seconds=duration_seconds,
        filament_grams=filament_grams,
        average_watts=usage.avg_watts,
        average_price=usage.avg_eur_per_kwh,
        electricity=electricity,
        filament=filament,
        total=round(electricity + filament, 4),
        spool_id=spool["id"] if spool else None,
        material=spool["material"] if spool else None,
    )
