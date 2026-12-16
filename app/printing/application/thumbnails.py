"""Finds the thumbnail of a file: stored by the printer, or embedded in the G-code."""

import base64
import logging
from typing import Any

from app.file_names import EmptyFileNameError
from app.printing.application.ports import FileStartReader, PrinterFiles, ThumbnailFiles, ThumbnailStore
from app.printing.domain.gcode_thumbnail_parser import extract_thumbnail_png
from app.printing.domain.printer_failures import FileDownloadFailedError, PrinterFileMissingError
from app.printing.domain.thumbnail import Thumbnail, ThumbnailNotFoundError, ThumbnailReadFailedError, pick_largest

log = logging.getLogger(__name__)


def decode_inline(thumbnail: dict[str, Any]) -> bytes | None:
    try:
        return base64.b64decode(thumbnail.get("data", ""))
    except Exception:
        return None


async def fetch_printer_thumbnail(
    printer: PrinterFiles, thumbnail_files: ThumbnailFiles, store: ThumbnailStore, filename: str
) -> Thumbnail:
    metadata = await printer.get_file_metadata(filename)
    thumbnails: list[dict[str, Any]] = metadata.get("thumbnails", [])
    if not thumbnails:
        store.store(filename, None)
        raise ThumbnailNotFoundError("No thumbnails")
    thumbnail = pick_largest(thumbnails)
    log.debug("thumbnail meta for %s: %s", filename, thumbnail)
    # Moonraker may return base64 data inline (no file fetch needed)
    inline_image = decode_inline(thumbnail) if thumbnail.get("data", "") else None
    if inline_image is not None:
        store.store(filename, inline_image)
        return Thumbnail(inline_image)
    relative_path = thumbnail.get("relative_path", "")
    if not relative_path:
        raise ThumbnailNotFoundError("No thumbnail path or data")
    downloaded = await thumbnail_files.download(relative_path)
    if downloaded is None:
        store.store(filename, None)
        raise ThumbnailNotFoundError(f"Thumbnail file not found: {relative_path}")
    store.store(filename, downloaded.image)
    return downloaded


async def read_stored_thumbnail(printer: PrinterFiles, thumbnail_files: ThumbnailFiles, filename: str) -> bytes | None:
    """The 3D preview stored by Moonraker in .thumbs/; a printer that fails has none."""
    try:
        thumbnails: list[dict] = (await printer.get_file_metadata(filename)).get("thumbnails", [])
        if not thumbnails:
            return None
        best = pick_largest(thumbnails)
        if best.get("data", ""):
            return base64.b64decode(best["data"])
        if not best.get("relative_path", ""):
            return None
        downloaded = await thumbnail_files.download(best["relative_path"])
        return downloaded.image if downloaded else None
    except Exception as exc:
        log.debug("Metadata thumbnail failed for %s: %s", filename, exc)
        raise ThumbnailReadFailedError(str(exc)) from exc


async def read_embedded_thumbnail(
    printer: PrinterFiles, read_file_start: FileStartReader, filename: str
) -> bytes | None:
    """The thumbnail comments in the gcode header."""
    try:
        return extract_thumbnail_png(await read_file_start(printer, filename))
    except (PrinterFileMissingError, FileDownloadFailedError, EmptyFileNameError):
        raise
    except Exception as exc:
        log.warning("Gcode fallback failed for %s: %s", filename, exc)
        raise ThumbnailReadFailedError(str(exc)) from exc


async def read_gcode_thumbnail(
    printer: PrinterFiles,
    thumbnail_files: ThumbnailFiles,
    read_file_start: FileStartReader,
    store: ThumbnailStore,
    filename: str,
) -> tuple[bytes | None, bool]:
    """The thumbnail of a file and whether a read failed on the way; a failed read is not a missing thumbnail."""
    failed = False
    try:
        image = await read_stored_thumbnail(printer, thumbnail_files, filename)
    except ThumbnailReadFailedError:
        image, failed = None, True
    if image:
        return image, failed
    try:
        return await read_embedded_thumbnail(printer, read_file_start, filename), failed
    except ThumbnailReadFailedError:
        return None, True
    except PrinterFileMissingError:
        store.store(filename, None)
        raise
