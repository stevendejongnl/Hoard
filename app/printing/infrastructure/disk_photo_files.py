"""The folders on disk that hold the photos of each print."""

from pathlib import Path


class DiskPhotoFiles:
    def __init__(self, root: Path) -> None:
        self.root = root

    def create_folder(self, job_id: str) -> Path:
        folder = self.root / job_id
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def write(self, folder: Path, filename: str, content: bytes) -> None:
        (folder / filename).write_bytes(content)

    def remove(self, folder: Path, filename: str) -> None:
        file_path = folder / filename
        if file_path.exists():
            file_path.unlink()

    def find(self, job_id: str, filename: str) -> Path | None:
        file_path = self.root / job_id / filename
        return file_path if file_path.exists() else None
