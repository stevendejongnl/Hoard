"""What the control context asks of the world, in its own words."""

from typing import Any, Protocol

from app.control.domain.errors import PrinterFailedError


class ControlLayoutRepository(Protocol):
    """The layout of the Control page for each device."""

    async def get_layout(self, device: str) -> dict[str, Any] | None: ...

    async def save_layout(self, device: str, layout: dict[str, Any]) -> None: ...

    async def delete_layout(self, device: str) -> None: ...


class PrinterLine(Protocol):
    """The one way to talk to the printer. A failure is a `PrinterFailedError` that explains the cause."""

    async def ask(self, path: str, **params: Any) -> Any: ...

    async def try_ask(self, path: str, **params: Any) -> Any | None:
        """The answer, or None when the printer cannot give one."""
        ...

    async def command(self, path: str, **data: Any) -> None: ...

    async def explain(self, failure: Exception) -> PrinterFailedError: ...


class RestartNotes(Protocol):
    def note_expected_restart(self) -> None: ...
