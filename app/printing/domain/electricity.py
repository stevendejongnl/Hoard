"""The electricity of a print and what the print cost."""

from dataclasses import dataclass
from typing import Any


@dataclass
class ElectricityUsage:
    energy_kwh: float
    avg_watts: float
    avg_eur_per_kwh: float


def price_costs(usage: ElectricityUsage, filament_g: float, cost_per_gram: float) -> dict[str, Any]:
    cost_electricity = round(usage.energy_kwh * usage.avg_eur_per_kwh, 4)
    cost_filament = round(filament_g * cost_per_gram, 4)
    return {
        "avg_watts": round(usage.avg_watts, 1),
        "avg_eur_per_kwh": round(usage.avg_eur_per_kwh, 4),
        "cost_electricity": cost_electricity,
        "cost_filament": cost_filament,
        "cost_total": round(cost_filament + cost_electricity, 4),
    }


def read_recorded_usage(recorded: dict[str, Any] | None) -> ElectricityUsage | None:
    """The electricity of a cost record; nothing when the record has no price or no electricity cost."""
    if not recorded or not recorded.get("avg_eur_per_kwh") or recorded.get("cost_electricity") is None:
        return None
    price = float(recorded["avg_eur_per_kwh"])
    return ElectricityUsage(
        energy_kwh=float(recorded["cost_electricity"]) / price,
        avg_watts=float(recorded.get("avg_watts") or 0),
        avg_eur_per_kwh=price,
    )
