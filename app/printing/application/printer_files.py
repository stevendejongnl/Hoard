"""The files of the printer: list them, put G-code on it and put a thumbnail into a file."""

from typing import Any

from app.printing.application.ports import PrinterFiles, StlRenderer
from app.printing.domain.gcode_thumbnail_parser import inject_thumbnails
from app.printing.domain.gcode_upload import ChecksumMismatchError, fingerprint
from app.printing.domain.printer_failures import (
    GcodeDownloadFailedError,
    ReuploadFailedError,
    ThumbnailRenderFailedError,
)


async def list_newest_first(printer: PrinterFiles) -> list[dict[str, Any]]:
    files = await printer.get_files()
    # Moonraker returns `path` — normalize to `filename` for the frontend
    for file in files:
        if "path" in file and "filename" not in file:
            file["filename"] = file["path"]
    return sorted(files, key=lambda file: file.get("modified", 0), reverse=True)


async def put_gcode_text(printer: PrinterFiles, filename: str, text: str, expected: str | None) -> dict[str, Any]:
    content = text.encode()
    received = fingerprint(content)
    if expected and expected.lower() != received:
        raise ChecksumMismatchError(received, expected.lower())
    await printer.upload_file(filename, content)
    return {"filename": filename, "size_bytes": len(content), "sha256": received}


async def add_stl_thumbnails(printer: PrinterFiles, render: StlRenderer, stl_bytes: bytes, filename: str) -> None:
    try:
        gcode_bytes = await printer.download_file(filename)
    except Exception as exc:
        raise GcodeDownloadFailedError(exc) from exc
    try:
        thumbnails = await render(stl_bytes)
    except Exception as exc:
        raise ThumbnailRenderFailedError(exc) from exc
    try:
        await printer.upload_file(filename, inject_thumbnails(gcode_bytes, thumbnails))
    except Exception as exc:
        raise ReuploadFailedError(exc) from exc
