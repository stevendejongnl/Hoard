"""Which printer objects of Klipper the health context reads, by the kind in front of the name."""

BOARD_PREFIX = "mcu"
TEMPERATURE_PREFIXES = (
    "extruder",
    "heater_bed",
    "heater_generic",
    "temperature_sensor",
    "temperature_fan",
    "temperature_probe",
    "temperature_host",
    "temperature_combined",
)
DRIVER_PREFIXES = ("tmc",)
FAN_PREFIXES = ("fan", "heater_fan", "controller_fan", "fan_generic", "temperature_fan")
FILAMENT_PREFIXES = ("filament_switch_sensor", "filament_motion_sensor")
SHOWN_OBJECT_PREFIXES = (
    BOARD_PREFIX,
    *TEMPERATURE_PREFIXES,
    *DRIVER_PREFIXES,
    *FAN_PREFIXES,
    *FILAMENT_PREFIXES,
    "toolhead",
    "system_stats",
    "print_stats",
)


def is_shown_object(name: str) -> bool:
    return name.split(" ", maxsplit=1)[0].startswith(SHOWN_OBJECT_PREFIXES)
