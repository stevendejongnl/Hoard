"""The webcam photos on disk, in the photo folder of their print."""

from collections.abc import Callable
from pathlib import Path


class DiskSnapshotFiles:
    def __init__(self, root: Path, epoch_seconds: Callable[[], float]) -> None:
        self.root = root
        self.epoch_seconds = epoch_seconds

    def save(self, job_id: str, image: bytes) -> str:
        if job_id in ("", ".", "..") or Path(job_id).name != job_id:
            raise ValueError(f"not a job id for a photo directory: {job_id!r}")
        folder = self.root / job_id
        folder.mkdir(parents=True, exist_ok=True)
        filename = self.find_free_name(folder)
        (folder / filename).write_bytes(image)
        return filename

    def find_free_name(self, folder: Path) -> str:
        stem = f"webcam_{int(self.epoch_seconds())}"
        candidates = [f"{stem}.jpg"] + [f"{stem}_{counter}.jpg" for counter in range(2, 1000)]
        return next(name for name in candidates if not (folder / name).exists())
