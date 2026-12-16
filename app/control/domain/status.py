"""What the cards of the Control page show, from the objects the printer reported."""

from app.control.domain.commands import HEATER_LABELS, is_locked

FAN_OBJECT_PREFIX = "fan_generic "


def list_fan_objects(objects: list[str]) -> list[str]:
    return sorted(name for name in objects if name.startswith(FAN_OBJECT_PREFIX))


def describe_heater(key: str, readings: dict) -> dict:
    return {
        "key": key,
        "label": HEATER_LABELS[key],
        "temperature": round(readings["temperature"], 1),
        "target": readings["target"],
    }


def describe_fans(status: dict, fan_objects: list[str]) -> list[dict]:
    fans = [{"key": "", "label": "Part fan", "percent": round(status["fan"]["speed"] * 100)}]
    for fan_object in fan_objects:
        name = fan_object.removeprefix(FAN_OBJECT_PREFIX)
        fans.append({"key": name, "label": name, "percent": round(status[fan_object]["speed"] * 100)})
    return fans


def describe_manual_probe(readings: dict) -> dict:
    return {"active": readings["is_active"], "z": readings["z_position"]}


def describe_status(status: dict, fan_objects: list[str]) -> dict:
    """What the cards of the Control page show, from the objects the printer reported."""
    state = status["print_stats"]["state"]
    x, y, z = status["toolhead"]["position"][:3]
    motion = status["gcode_move"]
    return {
        "state": state,
        "locked": is_locked(state),
        "position": {"x": x, "y": y, "z": z},
        "homed": status["toolhead"]["homed_axes"],
        "heaters": [describe_heater(key, status[key]) for key in HEATER_LABELS],
        "speed_percent": round(motion["speed_factor"] * 100),
        "flow_percent": round(motion["extrude_factor"] * 100),
        "z_offset": motion["homing_origin"][2],
        "manual_probe": describe_manual_probe(status["manual_probe"]),
        "fans": describe_fans(status, fan_objects),
    }


def describe_klipper_info(info: object) -> dict | None:
    """What Klipper says about itself, or None when the answer has no state."""
    try:
        return {"state": info["state"], "message": info.get("state_message", "")}  # type: ignore[index, attr-defined]
    except (KeyError, TypeError, AttributeError):
        return None
