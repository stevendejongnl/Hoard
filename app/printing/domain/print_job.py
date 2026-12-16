"""What Hoard keeps of a print: which fields can change, and how the stored JSON text is read."""

import json
from typing import Any

UPDATABLE_FIELDS = ("notes", "settings", "gcode_meta")
JSON_FIELDS = ("settings", "gcode_meta")


def select_updatable_fields(data: dict[str, Any]) -> dict[str, Any]:
    return {field: value for field, value in data.items() if field in UPDATABLE_FIELDS}


def decode_stored_json(text: str | None) -> Any:
    """The value of the stored text; nothing when there is no text or it is not JSON."""
    if text is None:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def read_print_job(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, **{field: decode_stored_json(row.get(field)) for field in JSON_FIELDS}}


def collect_print_changes(fields: dict[str, Any]) -> dict[str, Any]:
    """The fields of an update that hold a value, with the settings as the text that is stored."""
    changes = {key: value for key, value in fields.items() if value is not None}
    if "settings" in changes:
        changes["settings"] = json.dumps(changes["settings"])
    return changes
