"""What a printer that is switched off makes expected."""

from typing import Any

EXPECTED_FAULT_PREFIXES = ("klipper.", "board.")


def without_expected_faults(faults: list[dict[str, Any]], expected_off: bool) -> list[dict[str, Any]]:
    """A printer that is switched off is not running Klipper: that is no fault."""
    if not expected_off:
        return faults
    return [fault for fault in faults if not fault["key"].startswith(EXPECTED_FAULT_PREFIXES)]
