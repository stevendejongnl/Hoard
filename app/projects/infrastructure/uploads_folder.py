"""The uploads folder on the disk: the files of the projects and their covers."""

import os
import uuid
from pathlib import Path

from app.projects.domain.files import cover_file_name, cover_pattern, stored_upload_name


class UploadsFolder:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def save_upload(self, contents: bytes, original_name: str | None) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        stored_path = self.directory / stored_upload_name(uuid.uuid4().hex[:8], original_name)
        stored_path.write_bytes(contents)
        return str(stored_path)

    def remove_stored_file(self, path: str) -> None:
        try:
            os.remove(path)
        except OSError:
            pass

    def stored_file_exists(self, path: str) -> bool:
        return os.path.exists(path)

    def save_cover(self, project_id: int, version: str, extension: str, contents: bytes) -> None:
        stored = self.directory / cover_file_name(project_id, version, extension)
        stored.parent.mkdir(parents=True, exist_ok=True)
        stored.write_bytes(contents)
        self.remove_covers(project_id, keep=stored)

    def remove_covers(self, project_id: int, keep: Path | None = None) -> None:
        for path in self.cover_paths(project_id):
            if path != keep:
                path.unlink(missing_ok=True)

    def find_cover(self, project_id: int) -> str | None:
        paths = self.cover_paths(project_id)
        return str(paths[-1]) if paths else None

    def cover_paths(self, project_id: int) -> list[Path]:
        return sorted(self.directory.glob(cover_pattern(project_id)))
