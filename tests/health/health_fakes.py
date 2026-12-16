"""Readings of a printer's host, shared by the tests of the health context."""

from typing import Any

HEALTHY: dict[str, Any] = {
    "reachable": True,
    "proc_stats": {"throttled_state": {"bits": 0, "flags": []}},
    "server_info": {"klippy_state": "ready", "warnings": [], "failed_components": []},
    "printer_info": {"state": "ready", "state_message": "Printer is ready"},
    "system_info": {"service_state": {"klipper": {"active_state": "active", "sub_state": "running"}}},
    "objects": {
        "mcu": {"last_stats": {"bytes_invalid": 0}},
        "print_stats": {"state": "standby", "message": ""},
        "tmc2209 stepper_x": {"drv_status": {"cs_actual": 16}},
    },
}
