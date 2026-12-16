"""What the control context asks of the world, in its own words."""

from typing import Any, Protocol


class ControlLayoutRepository(Protocol):
    """The layout of the Control page for each device."""

    async def get_layout(self, device: str) -> dict[str, Any] | None: ...

    async def save_layout(self, device: str, layout: dict[str, Any]) -> None: ...

    async def delete_layout(self, device: str) -> None: ...
