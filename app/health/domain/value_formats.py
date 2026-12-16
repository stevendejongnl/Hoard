"""Turns a reported value into the text of a row, or None when there is nothing to show."""

import math
from typing import Any


def as_number(value: Any) -> float | None:
    """The value as a number, or None when Klipper reported something that is not a finite number."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def format_with_unit(value: Any, unit: str, decimals: int = 1) -> str | None:
    number = as_number(value)
    if number is None:
        return None
    return f"{number:.{decimals}f} {unit}"


def format_number(value: Any) -> str | None:
    number = as_number(value)
    return None if number is None else f"{number:.2f}"


def format_duration(seconds: Any) -> str | None:
    if seconds is None:
        return None
    hours, remainder = divmod(int(seconds), 3600)
    return f"{hours}h {remainder // 60}m"


def format_bytes(count: Any) -> str | None:
    if count is None:
        return None
    size = float(count)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
