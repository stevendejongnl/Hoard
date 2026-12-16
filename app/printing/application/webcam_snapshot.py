"""A webcam photo of a finished print."""

import logging

from app.printing.application.ports import PrintPhotoRepository, SnapshotFiles, Webcam

log = logging.getLogger(__name__)


class SnapshotTaker:
    def __init__(self, webcam: Webcam, files: SnapshotFiles, print_photos: PrintPhotoRepository) -> None:
        self.webcam = webcam
        self.files = files
        self.print_photos = print_photos

    async def take_webcam_snapshot(self, job_id: str) -> None:
        """Fetch a webcam snapshot and store it as a print photo. Errors are logged only."""
        try:
            snapshot_url = await self.webcam.read_snapshot_url()
            if not snapshot_url:
                return
            image = await self.webcam.download_snapshot(snapshot_url)
            filename = self.files.save(job_id, image)
            await self.print_photos.add_print_photo(job_id, filename, source="webcam")
            log.info("recorder: saved webcam snapshot for %s → %s", job_id, filename)
        except Exception as exc:
            log.warning("recorder: webcam snapshot failed for %s: %s", job_id, exc)
