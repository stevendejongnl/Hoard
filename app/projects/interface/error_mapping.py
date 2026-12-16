"""The status and the text that each project error gets on the wire."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from app.projects.domain.changes import NoProjectChangesError
from app.projects.domain.errors import (
    CoverImageTypeError,
    FileDownloadFailedError,
    GcodeStaysOnPrinterError,
    NoProjectCoverError,
    PrintNotLinkedError,
    PrintReadFailedError,
    ProjectFileMissingError,
    ProjectFileNotFoundError,
    ProjectLinkNotFoundError,
    ProjectNotFoundError,
    ProjectPrintNotFoundError,
)
from app.routes.error_response import FILE_DOWNLOAD_FAILED, PRINT_READ_FAILED, hide_failure

STATUS_AND_TEXT: dict[type[Exception], tuple[int, str]] = {
    ProjectNotFoundError: (404, "Project not found"),
    ProjectFileNotFoundError: (404, "File not found"),
    ProjectFileMissingError: (404, "File missing from disk"),
    ProjectLinkNotFoundError: (404, "Link not found"),
    ProjectPrintNotFoundError: (404, "Print not found"),
    PrintNotLinkedError: (404, "Print not linked to this project"),
    NoProjectCoverError: (404, "No cover image stored for this project"),
    NoProjectChangesError: (422, "No fields to update"),
    GcodeStaysOnPrinterError: (400, "A gcode file stays on the printer: add it to the project with add_file"),
    CoverImageTypeError: (400, "A cover must be a png, jpg, jpeg, webp or gif image"),
}
PRINTER_FAILURE_TEXTS: dict[type[Exception], str] = {
    FileDownloadFailedError: FILE_DOWNLOAD_FAILED,
    PrintReadFailedError: PRINT_READ_FAILED,
}


def http_error_of(error: Exception) -> HTTPException:
    if type(error) in PRINTER_FAILURE_TEXTS:
        return hide_failure(error.cause, PRINTER_FAILURE_TEXTS[type(error)])  # type: ignore[attr-defined]
    status, text = STATUS_AND_TEXT[type(error)]
    return HTTPException(status, text)


@contextmanager
def project_errors() -> Iterator[None]:
    """Turn a project error raised inside the block into the response of the route."""
    try:
        yield
    except (*STATUS_AND_TEXT, *PRINTER_FAILURE_TEXTS) as error:
        raise http_error_of(error) from error
