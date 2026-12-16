"""The shape of a section of rows, and how the builders find and name what goes in it."""

from typing import Any

Row = tuple[str, str, Any]
Section = dict[str, Any]


def humanize_name(name: str) -> str:
    """The kind of an object reads as words; the name after it stays as it is in the Klipper configuration."""
    kind, _, own_name = name.partition(" ")
    return f"{kind.replace('_', ' ').capitalize()} {own_name}".strip()


def object_kind(name: str) -> str:
    return name.split(" ", maxsplit=1)[0]


def objects_of_kinds(readings: dict[str, Any], prefixes: tuple[str, ...]) -> list[tuple[str, dict[str, Any]]]:
    objects = readings.get("objects", {})
    return [(name, value) for name, value in objects.items() if object_kind(name).startswith(prefixes)]


def create_section(key: str, title: str, rows: list[Row]) -> Section | None:
    shown = [
        {"key": f"{key}.{row_key}", "label": label, "value": str(value)}
        for row_key, label, value in rows
        if value not in (None, "")
    ]
    return {"key": key, "title": title, "rows": shown} if shown else None
