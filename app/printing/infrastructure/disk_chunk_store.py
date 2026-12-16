"""The folders on disk that hold the parts of unfinished uploads."""

import shutil
from pathlib import Path
from typing import BinaryIO

from app.printing.domain.chunked_upload import UPLOAD_ID_PATTERN, RefusedUploadError


def chunk_path(folder: Path, chunk_index: int) -> Path:
    return folder / f"chunk_{chunk_index:04d}"


class DiskChunkStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def find_upload(self, upload_id: str) -> Path:
        if not UPLOAD_ID_PATTERN.fullmatch(upload_id):
            raise RefusedUploadError("Invalid upload_id")
        folder = (self.directory / upload_id).resolve()
        if self.directory.resolve() not in folder.parents:
            raise RefusedUploadError("Invalid upload_id")
        return folder

    def create(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)

    def write_chunk(self, folder: Path, chunk_index: int, content: bytes) -> None:
        chunk_path(folder, chunk_index).write_bytes(content)

    def list_expected_chunks(self, folder: Path, total_chunks: int) -> list[Path]:
        """The chunks that belong to this upload; chunks of an earlier upload with more chunks are left out."""
        expected = (chunk_path(folder, index) for index in range(total_chunks))
        return [chunk_file for chunk_file in expected if chunk_file.exists()]

    def total_size(self, received: list[Path]) -> int:
        return sum(chunk_file.stat().st_size for chunk_file in received)

    def assemble(self, folder: Path, received: list[Path]) -> tuple[BinaryIO, int]:
        """Stream-assemble the chunks into one file; return it, open for reading, and its size."""
        target = folder / "_assembled"
        with target.open("wb") as out:
            for chunk_file in received:
                with chunk_file.open("rb") as chunk:
                    shutil.copyfileobj(chunk, out)
        return target.open("rb"), target.stat().st_size

    def remove(self, folder: Path) -> None:
        shutil.rmtree(folder, ignore_errors=True)
