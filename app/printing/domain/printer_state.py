"""The rules of the live printer state: how a status update of Klipper changes what is known of the printer."""

from typing import Any

from app.shared.domain.print_state import BUSY_PRINT_STATES

_ENDED_STATES = ("complete", "error", "cancelled")

_NOTIFICATIONS = {
    "complete": ("Print complete", "{filename} finished printing."),
    "error": ("Print failed", "{filename} hit an error."),
    "cancelled": ("Print cancelled", "{filename} was cancelled."),
}


def printer_state_defaults(previous: dict[str, Any]) -> dict[str, Any]:
    return {
        "state": previous.get("state", "standby"),
        "filename": previous.get("filename", ""),
        "progress": previous.get("progress", 0),
        "layer": previous.get("layer"),
        "layer_total": previous.get("layer_total"),
        "time_remaining": previous.get("time_remaining", 0),
        "filament_used": previous.get("filament_used", 0),
        "speed": previous.get("speed", 0),
        "z_position": previous.get("z_position", 0),
    }


def apply_print_stats(updated: dict[str, Any], print_stats: dict[str, Any]) -> None:
    for source, target in (
        ("state", "state"),
        ("filename", "filename"),
        ("print_duration", "time_remaining"),
        ("filament_used", "filament_used"),
    ):
        if source in print_stats:
            updated[target] = print_stats[source]
    info = print_stats.get("info") or {}
    if info.get("current_layer") is not None:
        updated["layer"] = info["current_layer"]
    if info.get("total_layer") is not None:
        updated["layer_total"] = info["total_layer"]


def apply_motion_report(updated: dict[str, Any], motion_report: dict[str, Any]) -> None:
    if "live_velocity" in motion_report:
        updated["speed"] = round(motion_report["live_velocity"], 1)
    position = motion_report.get("live_position")
    if position and len(position) >= 3:
        updated["z_position"] = round(position[2], 3)


def merge_printer_state(previous: dict[str, Any], status: dict[str, Any]) -> dict[str, Any]:
    updated = printer_state_defaults(previous)
    if status.get("print_stats"):
        apply_print_stats(updated, status["print_stats"])
    if status.get("motion_report"):
        apply_motion_report(updated, status["motion_report"])
    return updated


def has_printer_fields(status: dict[str, Any]) -> bool:
    fields = ("print_stats", "display_status", "virtual_sdcard", "motion_report")
    return any(status.get(field) for field in fields)


def is_standby_during_print(previous_state: Any, new_state: Any) -> bool:
    """Klipper briefly reports standby during a firmware_restart before it restores the active print."""
    return new_state == "standby" and previous_state in BUSY_PRINT_STATES


def is_print_ended(previous_state: Any, new_state: Any) -> bool:
    return new_state in _ENDED_STATES and previous_state in BUSY_PRINT_STATES and new_state != previous_state


def print_ended_message(updated: dict[str, Any]) -> tuple[str, str]:
    """The title and the body of the push message for a print that ended."""
    title, body_template = _NOTIFICATIONS[updated["state"]]
    return title, body_template.format(filename=updated.get("filename") or "Print")


def merge_temperatures(previous: dict[str, Any], extruder: dict[str, Any], bed: dict[str, Any]) -> dict[str, Any]:
    return {
        "hotend_actual": round(extruder.get("temperature", previous.get("hotend_actual", 0)), 1),
        "hotend_target": round(extruder.get("target", previous.get("hotend_target", 0)), 1),
        "bed_actual": round(bed.get("temperature", previous.get("bed_actual", 0)), 1),
        "bed_target": round(bed.get("target", previous.get("bed_target", 0)), 1),
    }
