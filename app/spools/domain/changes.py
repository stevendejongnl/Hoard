"""The rule of a spool update."""

from collections.abc import Mapping
from typing import Any


class NoSpoolChangesError(Exception):
    """An update names no field."""


def collect_spool_changes(fields: Mapping[str, Any]) -> dict[str, Any]:
    """Only the given fields change, and an empty tag clears the tag."""
    changes = {key: value for key, value in fields.items() if value is not None}
    if not changes:
        raise NoSpoolChangesError
    if changes.get("tag_id") == "":
        changes["tag_id"] = None
    return changes
