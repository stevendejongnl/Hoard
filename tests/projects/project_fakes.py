"""Hand-written fakes of the ports of the projects context."""

from collections.abc import Awaitable, Callable
from typing import Any


class FakeProjectCache:
    def __init__(self) -> None:
        self.invalidated: list[str] = []

    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any:
        return await fetch()

    async def invalidate(self, *keys: str) -> None:
        self.invalidated.extend(keys)

    async def invalidate_prefix(self, prefix: str) -> None:
        self.invalidated.append(prefix)


class FakeLinkReader:
    """Answers the metadata that is set for an address, or raises the error that is set."""

    def __init__(self, metadata: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self.metadata = metadata or {}
        self.error = error
        self.read: list[str] = []

    async def __call__(self, url: str) -> dict[str, Any]:
        self.read.append(url)
        if self.error is not None:
            raise self.error
        return self.metadata


class FakeUploadStore:
    """Keeps the files of the uploads folder in memory, in the order they were stored."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.covers: dict[int, tuple[str, bytes]] = {}
        self.removed: list[str] = []
        self.cover_removals: list[int] = []

    def save_upload(self, contents: bytes, original_name: str | None) -> str:
        path = f"/uploads/{len(self.files)}_{original_name}"
        self.files[path] = contents
        return path

    def remove_stored_file(self, path: str) -> None:
        self.removed.append(path)
        self.files.pop(path, None)

    def stored_file_exists(self, path: str) -> bool:
        return path in self.files

    def save_cover(self, project_id: int, version: str, extension: str, contents: bytes) -> None:
        self.covers[project_id] = (f"cover_{project_id}_{version}{extension}", contents)

    def remove_covers(self, project_id: int) -> None:
        self.cover_removals.append(project_id)
        self.covers.pop(project_id, None)

    def find_cover(self, project_id: int) -> str | None:
        stored = self.covers.get(project_id)
        return stored[0] if stored else None


class FakePrinterFiles:
    """Answers the contents that are set for a file name, or raises the error that is set."""

    def __init__(self, contents: dict[str, bytes] | None = None, error: Exception | None = None) -> None:
        self.contents = contents or {}
        self.error = error
        self.downloaded: list[str] = []

    async def download_file(self, filename: str) -> bytes:
        self.downloaded.append(filename)
        if self.error is not None:
            raise self.error
        return self.contents[filename]


class FakeJobReader:
    """Answers the job that is set, or raises the error that is set."""

    def __init__(self, job: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self.job = job or {}
        self.error = error
        self.read: list[str] = []

    async def read_job(self, job_id: str) -> dict[str, Any]:
        self.read.append(job_id)
        if self.error is not None:
            raise self.error
        return self.job


class FakeCostLookup:
    """Answers the cost at an end time and the recent history that are set; an error is raised when it is set."""

    def __init__(
        self,
        at_end_time: float | None = None,
        history: list[dict[str, Any]] | None = None,
        end_time_error: Exception | None = None,
    ) -> None:
        self.at_end_time = at_end_time
        self.history = history or []
        self.end_time_error = end_time_error
        self.asked_end_times: list[tuple[str, float]] = []
        self.history_limits: list[int] = []

    async def cost_at_end_time(self, filename: str, end_time: float) -> float | None:
        self.asked_end_times.append((filename, end_time))
        if self.end_time_error is not None:
            raise self.end_time_error
        return self.at_end_time

    async def recent_prints(self, limit: int) -> list[dict[str, Any]]:
        self.history_limits.append(limit)
        return self.history


class FakeSpawner:
    """Keeps the work that was handed over, so a test can run it."""

    def __init__(self) -> None:
        self.spawned: list[tuple[str, Any]] = []

    def __call__(self, name: str, work: Any) -> None:
        self.spawned.append((name, work))
