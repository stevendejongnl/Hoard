"""The one error shape of the routes that ask the printer, and the fixed texts of a failed request."""

import logging
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel

log = logging.getLogger(__name__)

LIST_FILES_FAILED = "The printer could not list its files. Try again."
METADATA_FAILED = "The printer could not give the metadata of the file. Try again."
THUMBNAIL_FAILED = "The printer could not give a thumbnail. Try again."
FILE_DOWNLOAD_FAILED = "The printer could not give the file. Try again."
GCODE_DOWNLOAD_FAILED = "The printer could not give the G-code. Try again."
REUPLOAD_FAILED = "The printer did not accept the changed file. Try again."
UPLOAD_FAILED = "The printer did not accept the upload. Try again."
ASSEMBLED_UPLOAD_FAILED = "The printer did not accept the assembled upload. Try again."
PRINT_READ_FAILED = "The printer could not give the print. Try again."


class ErrorBody(BaseModel):
    detail: str


PRINTER_FAILURE_RESPONSES: dict[int | str, dict[str, Any]] = {
    502: {
        "model": ErrorBody,
        "description": "The printer failed or cannot be reached. The detail is a fixed text; the cause is in the log.",
    }
}


def hide_failure(failure: Exception, text: str) -> HTTPException:
    """The 502 to raise for a failed request to the printer: the fixed text for the client, the cause in the log."""
    log.warning("%s (%s: %s)", text, type(failure).__name__, failure)
    return HTTPException(502, text)
