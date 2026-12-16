"""What the file library and the live printer state need from the outside, in the words of the printing context."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Protocol

from app.printing.domain.thumbnail import CachedThumbnail, Thumbnail


class PrinterFiles(Protocol):
    async def get_files(self) -> Any: ...

    async def get_file_metadata(self, filename: str) -> Any: ...

    async def download_file(self, filename: str) -> Any: ...

    async def download_file_partial(self, filename: str, size: int = ...) -> Any: ...

    async def upload_file(self, filename: str, content: Any) -> Any: ...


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
    """The adapters of the file library, built from the collaborators of a request."""

    chunk_store: Callable[[Path], ChunkStore]
    thumbnail_files: Callable[[Callable[[], Any], str], ThumbnailFiles]
    read_file_start: FileStartReader
    render_stl_thumbnails: StlRenderer
