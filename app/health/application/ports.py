"""What the health context asks of the world, in its own words."""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

Clock = Callable[[], float]
Sleep = Callable[[float], Awaitable[None]]
ExpectedOffReader = Callable[[], bool]


class HostReadingsSource(Protocol):
    async def read(self, path: str, **params: str) -> dict[str, Any] | None:
        """One answer of the printer's host, or None when the read failed."""
        ...


class ProcessStatsSource(Protocol):
    async def get_proc_stats(self) -> dict[str, Any]: ...

    async def get(self, path: str) -> Any: ...


class SystemFaultHistory(Protocol):
    async def list_system_faults(self) -> list[dict[str, Any]]: ...


class SystemFaultRecorder(Protocol):
    async def record_system_faults(self, faults: list[Any], now: int) -> None: ...

    async def prune_system_faults(self) -> None: ...


class HiddenRowsRepository(Protocol):
    async def list_hidden_system_rows(self) -> list[str]: ...

    async def set_hidden_system_rows(self, keys: list[str]) -> None: ...


class EventPublisher(Protocol):
    async def broadcast(self, event: str, data: dict[str, Any]) -> None: ...
