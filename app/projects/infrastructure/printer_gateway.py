"""What the projects read from the printer and from the cost history."""

from collections.abc import Awaitable
from typing import Any, Protocol


class PrinterClient(Protocol):
    async def get(self, *arguments: Any, **options: Any) -> Any: ...

    async def download_file(self, *arguments: Any, **options: Any) -> Any: ...


class CostHistory(Protocol):
    def query_by_end_time(self, filename: str, end_time_s: float) -> Awaitable[dict[str, Any] | None]: ...

    def query_history(self, limit: int = 20, offset: int = 0) -> Awaitable[list[dict[str, Any]]]: ...


class MoonrakerPrinterFiles:
    def __init__(self, printer: PrinterClient) -> None:
        self.printer = printer

    async def download_file(self, filename: str) -> bytes:
        return await self.printer.download_file(filename)


class MoonrakerJobReader:
    def __init__(self, printer: PrinterClient) -> None:
        self.printer = printer

    async def read_job(self, job_id: str) -> dict[str, Any]:
        answer = await self.printer.get("/server/history/job", uid=job_id)
        return answer.get("job", {})


class InfluxCostLookup:
    def __init__(self, history: CostHistory) -> None:
        self.history = history

    async def cost_at_end_time(self, filename: str, end_time: float) -> float | None:
        point = await self.history.query_by_end_time(filename, end_time)
        if point and point.get("cost_total") is not None:
            return point["cost_total"]
        return None

    async def recent_prints(self, limit: int) -> list[dict[str, Any]]:
        return await self.history.query_history(limit=limit)
