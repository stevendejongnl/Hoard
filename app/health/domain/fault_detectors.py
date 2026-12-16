"""Finds what is wrong in what the printer's host reports."""

from typing import Any

from app.health.domain.system_fault import Fault, create_fault

# throttled_state flag -> (key, severity, title)
THROTTLE_FAULTS = {
    "Under-Voltage Detected": ("under_voltage", "error", "Under-voltage"),
    "Frequency Capped": ("frequency_capped", "error", "CPU frequency capped"),
    "Currently Throttled": ("throttled", "error", "CPU throttled"),
    "Temperature Limit Active": ("temperature_limit", "error", "CPU temperature limit"),
    "Previously Under-Volted": ("previously_under_volted", "warning", "Under-voltage since boot"),
    "Previously Frequency Capped": ("previously_frequency_capped", "warning", "CPU frequency capped since boot"),
    "Previously Throttled": ("previously_throttled", "warning", "CPU throttled since boot"),
    "Previously Temperature Limited": ("previously_temperature_limited", "warning", "CPU temperature limit since boot"),
}
# drv_status flag of a Trinamic driver -> (severity, title); its other fields are ordinary readings
DRIVER_FAULTS = {
    "ot": ("error", "over temperature"),
    "otpw": ("warning", "over temperature warning"),
    "s2ga": ("error", "short to ground on coil A"),
    "s2gb": ("error", "short to ground on coil B"),
    "s2vsa": ("error", "short to supply on coil A"),
    "s2vsb": ("error", "short to supply on coil B"),
    "ola": ("warning", "open load on coil A"),
    "olb": ("warning", "open load on coil B"),
    "uv_cp": ("error", "charge pump under-voltage"),
    "drv_err": ("error", "driver error"),
}
KLIPPER_FAULT_STATES = ("error", "shutdown")
FAILED_SERVICE_STATE = "failed"


def detect_throttling(readings: dict[str, Any]) -> list[Fault]:
    flags = readings.get("proc_stats", {}).get("throttled_state", {}).get("flags", [])
    known_flags = [THROTTLE_FAULTS[flag] for flag in flags if flag in THROTTLE_FAULTS]
    return [create_fault(f"host.{key}", severity, "Host", title) for key, severity, title in known_flags]


def detect_klipper(readings: dict[str, Any]) -> list[Fault]:
    printer_info = readings.get("printer_info", {})
    state = printer_info.get("state")
    if state in KLIPPER_FAULT_STATES:
        detail = printer_info.get("state_message", "")
        return [create_fault(f"klipper.{state}", "error", "Klipper", f"Klipper {state}", detail)]
    if readings.get("server_info", {}).get("klippy_state") == "disconnected":
        return [create_fault("klipper.disconnected", "error", "Klipper", "Klipper is not connected")]
    return []


def detect_moonraker(readings: dict[str, Any]) -> list[Fault]:
    server_info = readings.get("server_info", {})
    warnings = [
        create_fault(f"moonraker.warning.{text}", "warning", "Moonraker", "Moonraker warning", text)
        for text in server_info.get("warnings", [])
    ]
    failed = [
        create_fault(f"moonraker.failed.{name}", "error", "Moonraker", "Moonraker component failed", name)
        for name in server_info.get("failed_components", [])
    ]
    return [*warnings, *failed]


def detect_print(readings: dict[str, Any]) -> list[Fault]:
    print_stats = readings.get("objects", {}).get("print_stats", {})
    if print_stats.get("state") != "error":
        return []
    return [create_fault("print.error", "error", "Print", "Print failed", print_stats.get("message", ""))]


def detect_services(readings: dict[str, Any]) -> list[Fault]:
    states = readings.get("system_info", {}).get("service_state", {})
    return [
        create_fault(f"service.{name}", "error", "Service", f"Service {name} failed", state.get("sub_state", ""))
        for name, state in states.items()
        if state.get("active_state") == FAILED_SERVICE_STATE
    ]


def detect_boards(readings: dict[str, Any]) -> list[Fault]:
    faults = []
    for name, board in readings.get("objects", {}).items():
        invalid_bytes = board.get("last_stats", {}).get("bytes_invalid", 0) if name.startswith("mcu") else 0
        if invalid_bytes:
            detail = f"{invalid_bytes} invalid bytes on the connection"
            faults.append(create_fault(f"board.{name}.invalid_bytes", "warning", name, "Board connection", detail))
    return faults


def detect_driver(name: str, driver: dict[str, Any]) -> list[Fault]:
    status = driver.get("drv_status") or {}
    return [
        create_fault(f"driver.{name}.{flag}", *DRIVER_FAULTS[flag][:1], name, DRIVER_FAULTS[flag][1].capitalize())
        for flag in sorted(status)
        if flag in DRIVER_FAULTS and status[flag]
    ]


def detect_drivers(readings: dict[str, Any]) -> list[Fault]:
    objects = readings.get("objects", {})
    return [
        fault for name, driver in objects.items() if name.startswith("tmc") for fault in detect_driver(name, driver)
    ]


DETECTORS = (
    detect_klipper,
    detect_print,
    detect_throttling,
    detect_moonraker,
    detect_services,
    detect_boards,
    detect_drivers,
)


def detect_faults(readings: dict[str, Any]) -> list[Fault]:
    """What is wrong right now. A host that does not answer leaves nothing else to look at."""
    if not readings.get("reachable", True):
        return [create_fault("host.unreachable", "error", "Host", "The printer's host does not answer")]
    return [fault for detect in DETECTORS for fault in detect(readings)]
