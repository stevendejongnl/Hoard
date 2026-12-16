"""The rule of a project update."""

from typing import Any


class NoProjectChangesError(Exception):
    """An update that changes no field."""


def collect_project_changes(name: str | None, notes: str | None, notes_given: bool) -> dict[str, Any]:
    """The fields to store: a null is ignored, except for the notes, where an empty value clears them."""
    changes: dict[str, Any] = {}
    if name is not None:
        changes["name"] = name
    if notes_given:
        changes["notes"] = notes or None
    if not changes:
        raise NoProjectChangesError
    return changes
