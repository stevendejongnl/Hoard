"""The layouts of the Control page in memory, for a test or an app that keeps nothing."""

import json
from typing import Any


class InMemoryControlLayoutRepository:
    def __init__(self) -> None:
        self.layouts: dict[str, str] = {}

    async def get_layout(self, device: str) -> dict[str, Any] | None:
        stored = self.layouts.get(device)
        return json.loads(stored) if stored else None

    async def save_layout(self, device: str, layout: dict[str, Any]) -> None:
        self.layouts[device] = json.dumps(layout)

    async def delete_layout(self, device: str) -> None:
        self.layouts.pop(device, None)
