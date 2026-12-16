"""The photos of a print: their records and their files."""

import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from app.printing.application.ports import PhotoFiles, PrintPhotoRepository
from app.printing.domain.photo_files import is_single_path_part, name_uploaded_photo
from app.printing.domain.print_errors import InvalidJobIdError, PhotoNotFoundError
from app.shared.application.ports import Cache

log = logging.getLogger(__name__)


class PhotoAlbum:
    def __init__(self, print_photos: PrintPhotoRepository, files: PhotoFiles, cache: Cache) -> None:
        self.print_photos = print_photos
        self.files = files
        self.cache = cache

    async def list_photos(self, job_id: str) -> list[dict[str, Any]]:
        return await self.print_photos.list_print_photos(job_id)

    async def add(
        self, job_id: str, original_name: str | None, read_content: Callable[[], Awaitable[bytes]]
    ) -> dict[str, Any]:
        filename = name_uploaded_photo(original_name, time.time())
        folder = self.create_folder(job_id)
        self.files.write(folder, filename, await read_content())
        result = await self.print_photos.add_print_photo(job_id, filename, source="upload")
        await self.cache.invalidate(f"print:{job_id}")
        return result

    async def delete(self, job_id: str, photo_id: int) -> None:
        photos = await self.print_photos.list_print_photos(job_id)
        photo = next((photo for photo in photos if photo["id"] == photo_id), None)
        if not photo:
            raise PhotoNotFoundError
        self.remove_file(job_id, photo["filename"])
        await self.print_photos.delete_print_photo(photo_id)
        await self.cache.invalidate(f"print:{job_id}")

    def find_file(self, job_id: str, filename: str) -> Path:
        if not (is_single_path_part(job_id) and is_single_path_part(filename)):
            raise PhotoNotFoundError
        file_path = self.files.find(job_id, filename)
        if file_path is None:
            raise PhotoNotFoundError
        return file_path

    def create_folder(self, job_id: str) -> Path:
        """Return (and create) the photo folder of a job."""
        if not is_single_path_part(job_id):
            raise InvalidJobIdError
        return self.files.create_folder(job_id)

    def remove_file(self, job_id: str, filename: str) -> None:
        """Remove the file of a photo from the disk (best-effort)."""
        try:
            self.files.remove(self.create_folder(job_id), filename)
        except Exception as exc:
            log.warning("prints: failed to delete photo file %s: %s", filename, exc)
