"""What a length of filament weighs, and how a spool is shown next to a print."""

import math
from typing import Any

# PLA of 1.75 mm: the cross section times the density, per millimetre of filament.
MM_TO_GRAMS = math.pi * (0.875**2) * 1.24 * 0.001


def grams_of_length(millimeters: float) -> float:
    return round(millimeters * MM_TO_GRAMS, 2)


def grams_of_job(job: dict[str, Any]) -> float:
    """The weight of the filament that the printer says a job fed."""
    return grams_of_length(float(job.get("filament_used") or 0))


def describe_print_spool(print_spool: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": print_spool.get("spool_id"),
        "brand": print_spool.get("brand"),
        "material": print_spool.get("material"),
        "color": print_spool.get("color"),
        "color_hex": print_spool.get("color_hex"),
    }
