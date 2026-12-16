"""The auto power-off settings in memory, for a test or an app that keeps nothing."""

from typing import Any


class InMemoryAutoPowerOffSettingsStore:
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    async def load_values(self) -> dict[str, Any]:
        return dict(self.values)

    async def save_values(self, values: dict[str, Any]) -> None:
        self.values.update(values)
