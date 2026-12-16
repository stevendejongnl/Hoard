"""The section about the computer that runs the printer."""

from typing import Any

from app.health.domain.section_rows import Row, Section, create_section
from app.health.domain.value_formats import format_duration, format_number, format_with_unit

UNDER_VOLTAGE_FLAGS = ("Under-Voltage Detected", "Previously Under-Volted")
THROTTLE_ROWS = (
    ("Frequency capped", "Frequency Capped", "Previously Frequency Capped"),
    ("Currently throttled", "Currently Throttled", "Previously Throttled"),
    ("Temperature limit", "Temperature Limit Active", "Previously Temperature Limited"),
)


def format_percentage_used(memory: dict[str, Any]) -> str | None:
    if not memory.get("total"):
        return None
    return f"{memory.get('used', 0) / memory['total'] * 100:.1f} %"


def format_memory_total(cpu_info: dict[str, Any]) -> str | None:
    if cpu_info.get("total_memory") is None:
        return None
    return f"{cpu_info['total_memory']} {cpu_info.get('memory_units', '')}".strip()


def format_flag(flags: list[str], current: str, earlier: str) -> str:
    if current in flags:
        return "Yes, now"
    return "Since boot" if earlier in flags else "No"


def throttle_rows(proc_stats: dict[str, Any]) -> list[Row]:
    throttled_state = proc_stats.get("throttled_state")
    if throttled_state is None:
        return []
    flags = throttled_state.get("flags", [])
    rows: list[Row] = [("under_voltage", "Under-voltage", format_flag(flags, *UNDER_VOLTAGE_FLAGS))]
    for label, current, earlier in THROTTLE_ROWS:
        rows.append((label.lower().replace(" ", "_"), label, format_flag(flags, current, earlier)))
    return rows


def core_rows(proc_stats: dict[str, Any]) -> list[Row]:
    usage = proc_stats.get("system_cpu_usage", {})
    return [(name, name.upper(), format_with_unit(value, "%")) for name, value in usage.items() if name != "cpu"]


def build_host(readings: dict[str, Any]) -> Section | None:
    system_info = readings.get("system_info", {})
    proc_stats = readings.get("proc_stats", {})
    cpu_info = system_info.get("cpu_info", {})
    usage = proc_stats.get("system_cpu_usage", {})
    stats = readings.get("objects", {}).get("system_stats", {})
    rows: list[Row] = [
        ("model", "Model", cpu_info.get("model")),
        ("hardware", "Hardware", cpu_info.get("hardware_desc")),
        ("processor", "Processor", cpu_info.get("cpu_desc")),
        ("architecture", "Architecture", cpu_info.get("processor")),
        ("bits", "Bits", cpu_info.get("bits")),
        ("cpu_cores", "CPU cores", cpu_info.get("cpu_count")),
        ("memory_total", "Memory", format_memory_total(cpu_info)),
        ("operating_system", "Operating system", system_info.get("distribution", {}).get("name")),
        ("virtualization", "Virtualization", system_info.get("virtualization", {}).get("virt_type")),
        ("cpu_temperature", "CPU temperature", format_with_unit(proc_stats.get("cpu_temp"), "°C")),
        ("cpu_load", "CPU load", format_with_unit(usage.get("cpu"), "%")),
        *core_rows(proc_stats),
        ("memory_used", "Memory used", format_percentage_used(proc_stats.get("system_memory", {}))),
        ("system_load", "System load", format_number(stats.get("sysload"))),
        ("uptime", "Uptime", format_duration(proc_stats.get("system_uptime"))),
        ("connections", "Websocket connections", proc_stats.get("websocket_connections")),
        *throttle_rows(proc_stats),
    ]
    return create_section("host", "Host", rows)
