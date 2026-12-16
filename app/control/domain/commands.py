"""What the Control page may ask of the printer: the limits of each value and the G-code line it becomes."""

from collections.abc import Sequence

from app.shared.domain.print_state import BUSY_PRINT_STATES

HEATER_LIMITS = {"extruder": 300, "heater_bed": 130}
HEATER_LABELS = {"extruder": "Nozzle", "heater_bed": "Bed"}
MACRO_NAME_PATTERN = r"^[A-Za-z0-9_]+$"

MOVE_DISTANCE_LIMIT = 200
MOVE_SPEED_LIMIT = 30000
MOVE_DEFAULT_SPEED = 6000
EXTRUDE_LENGTH_LIMIT = 100
EXTRUDE_SPEED_LIMIT = 1200
EXTRUDE_DEFAULT_SPEED = 300
SPEED_PERCENT_MINIMUM = 10
SPEED_PERCENT_MAXIMUM = 300
FLOW_PERCENT_MINIMUM = 50
FLOW_PERCENT_MAXIMUM = 200
BABYSTEP_LIMIT = 1
PROBE_STEP_LIMIT = 1

CALIBRATION_STEPS = {
    "bed_mesh": "BED_MESH_CALIBRATE",
    "screws_tilt": "SCREWS_TILT_CALCULATE",
    "manual_probe": "MANUAL_PROBE",
    "accept": "ACCEPT",
    "abort": "ABORT",
    "probe_calibrate": "PROBE_CALIBRATE",
    "apply_probe_offset": "Z_OFFSET_APPLY_PROBE",
}


def is_locked(state: str) -> bool:
    return state in BUSY_PRINT_STATES


def number(value: float) -> str:
    return f"{value:g}"


def move_script(axis: str, distance: float, speed: int) -> str:
    return "\n".join(["G91", f"G1 {axis.upper()}{number(distance)} F{speed}", "G90"])


def home_script(axes: Sequence[str]) -> str:
    return " ".join(["G28", *(axis.upper() for axis in axes)])


def extrude_script(length: float, speed: int) -> str:
    return "\n".join(["M83", f"G1 E{number(length)} F{speed}"])


def heater_limit_text(heater: str, target: float) -> str | None:
    """The refusal for a target above the limit of the heater, or None when the target is allowed."""
    if target <= HEATER_LIMITS[heater]:
        return None
    return f"The {HEATER_LABELS[heater].lower()} goes up to {HEATER_LIMITS[heater]} °C, not {number(target)} °C"


def temperature_script(heater: str, target: float) -> str:
    return f"SET_HEATER_TEMPERATURE HEATER={heater} TARGET={number(target)}"


def speed_script(percent: int) -> str:
    return f"M220 S{percent}"


def flow_script(percent: int) -> str:
    return f"M221 S{percent}"


def fan_script(percent: int, name: str | None) -> str:
    """The part fan when no name is given, otherwise the named fan."""
    if name:
        return f"SET_FAN_SPEED FAN={name} SPEED={number(percent / 100)}"
    return f"M106 S{round(percent * 255 / 100)}"


def babystep_script(offset: float) -> str:
    return f"SET_GCODE_OFFSET Z_ADJUST={number(offset)} MOVE=1"


def probe_script(direction: str, step: float) -> str:
    sign = "+" if direction == "up" else "-"
    return f"TESTZ Z={sign}{number(step)}"
