"""What the file library, the live printer state and the print records need from the outside, in the words of the
printing context."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO, Protocol

from app.printing.domain.thumbnail import CachedThumbnail, Thumbnail


class PrinterFiles(Protocol):
    async def get_files(self) -> Any: ...

    async def get_file_metadata(self, filename: str) -> Any: ...

    async def download_file(self, filename: str) -> Any: ...

    async def download_file_partial(self, filename: str, size: int = ...) -> Any: ...

    async def upload_file(self, filename: str, content: Any) -> Any: ...


class PrintJobRepository(Protocol):
    async def get_or_create_print_job(self, job_id: str) -> dict[str, Any]: ...

    async def update_print_job(self, job_id: str, data: dict[str, Any]) -> dict[str, Any]: ...

    async def set_print_end_time(self, job_id: str, end_time: int) -> None: ...

    async def bulk_set_print_end_times(self, job_end_times: dict[str, int]) -> None: ...


class PrintPhotoRepository(Protocol):
    async def add_print_photo(self, job_id: str, filename: str, source: str) -> dict[str, Any]: ...

    async def list_print_photos(self, job_id: str) -> list[dict[str, Any]]: ...

    async def delete_print_photo(self, photo_id: int) -> None: ...

    async def cleanup_stale_webcam_photos(self, grace_s: int = ...) -> int: ...

    async def delete_stale_webcam_photos(self, job_id: str, print_end_time: int, grace_s: int = ...) -> int: ...


class PrintDetailCounts(Protocol):
    async def get_print_detail_counts(self, job_ids: list[str]) -> dict[str, dict[str, Any]]: ...


class PrintHistorySource(Protocol):
    async def get(self, path: str, **params: Any) -> Any: ...


class PrintedJobs(Protocol):
    async def list_jobs(self, lookback: int) -> list[dict[str, Any]]: ...

    async def read_job(self, job_id: str) -> dict[str, Any]: ...

    async def read_filament_weight(self, filename: str) -> float: ...


class Webcam(Protocol):
    async def read_snapshot_url(self) -> str:
        """Empty when the printer has no webcam with a snapshot."""
        ...

    async def download_snapshot(self, snapshot_url: str) -> bytes: ...


class SnapshotFiles(Protocol):
    def save(self, job_id: str, image: bytes) -> str:
        """Returns the name of the new file."""
        ...


class HistoryEvents(Protocol):
    async def broadcast(self, event: str, data: dict[str, Any]) -> None: ...


GcodeMetaExtractor = Callable[[str], Awaitable[dict | None]]
Sleep = Callable[[float], Awaitable[None]]
TaskStarter = Callable[[Any], Any]
Clock = Callable[[], datetime]


class CostLedger(Protocol):
    def query_history_between(self, start: datetime, stop: datetime) -> Awaitable[list[dict[str, Any]]]: ...

    def query_by_end_time(self, filename: str, end_time_s: float) -> Awaitable[dict[str, Any] | None]: ...

    def delete_print_job(self, timestamp: datetime, filename: str) -> Awaitable[None]: ...

    def write_print_job(
        self,
        *,
        timestamp: datetime,
        filename: str,
        spool_id: int | None,
        material: str | None,
        duration_s: float,
        filament_g: float,
        avg_watts: float,
        avg_eur_per_kwh: float,
        cost_electricity: float,
        cost_filament: float,
        cost_total: float,
        job_id: str | None = None,
    ) -> Awaitable[None]: ...


class PrintCache(Protocol):
    async def get_or_set(self, key: str, load: Callable[[], Awaitable[Any]], ttl: int) -> Any: ...

    async def invalidate(self, *keys: str) -> None: ...

    async def invalidate_prefix(self, prefix: str) -> None: ...


class RecordedCosts(CostLedger, Protocol):
    def query_history(self, limit: int) -> Awaitable[list[dict[str, Any]]]: ...


class PhotoFiles(Protocol):
    def create_folder(self, job_id: str) -> Path: ...

    def write(self, folder: Path, filename: str, content: bytes) -> None: ...

    def remove(self, folder: Path, filename: str) -> None: ...

    def find(self, job_id: str, filename: str) -> Path | None: ...


class ThumbnailStore(Protocol):
    def find(self, filename: str) -> CachedThumbnail | None: ...

    def store(self, filename: str, image: bytes | None) -> None: ...

    def forget(self, filename: str) -> None: ...

    def forget_all(self) -> None: ...


class ThumbnailFiles(Protocol):
    async def download(self, relative_path: str) -> Thumbnail | None:
        """None when the printer has no such file; ThumbnailReadFailedError when it could not be reached."""
        ...


class ChunkStore(Protocol):
    def find_upload(self, upload_id: str) -> Path: ...

    def create(self, folder: Path) -> None: ...

    def write_chunk(self, folder: Path, chunk_index: int, content: bytes) -> None: ...

    def list_expected_chunks(self, folder: Path, total_chunks: int) -> list[Path]: ...

    def total_size(self, received: list[Path]) -> int: ...

    def assemble(self, folder: Path, received: list[Path]) -> tuple[BinaryIO, int]: ...

    def remove(self, folder: Path) -> None: ...


NotifyHandler = Callable[[list[Any]], Awaitable[None]]


class PrinterStatusSource(Protocol):
    async def get(self, path: str, **params: Any) -> Any: ...

    def handlers_for(self, method: str) -> list[NotifyHandler]: ...


class PrinterEvents(Protocol):
    def last_value(self, event: str) -> dict[str, Any]: ...

    async def broadcast(self, event: str, data: dict[str, Any]) -> None: ...


class Notifier(Protocol):
    async def notify(self, title: str, body: str, url: str = ...) -> Any: ...


FileStartReader = Callable[[PrinterFiles, str], Awaitable[bytes]]
StlRenderer = Callable[[bytes], Awaitable[list[tuple[int, int, bytes]]]]


@dataclass(frozen=True)
class PrintingAdapters:
    """The adapters of the file library and the photos, built from the collaborators of a request."""

    chunk_store: Callable[[Path], ChunkStore]
    thumbnail_files: Callable[[Callable[[], Any], str], ThumbnailFiles]
    read_file_start: FileStartReader
    render_stl_thumbnails: StlRenderer
    photo_files: Callable[[Path], PhotoFiles]
