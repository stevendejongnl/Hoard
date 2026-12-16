"""The status and the text that each control error gets on the wire."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from app.control.domain.errors import (
    CalibrationStepNotFoundError,
    LogNotFoundError,
    NothingToSaveError,
    PrinterFailedError,
    PrinterLockedError,
    PrinterObjectMissingError,
)

STATUS_AND_TEXT: dict[type[Exception], tuple[int, str]] = {
    PrinterLockedError: (409, "Locked while the printer is printing"),
    NothingToSaveError: (409, "Nothing is waiting to be saved"),
    CalibrationStepNotFoundError: (404, "Calibration step not found"),
    LogNotFoundError: (404, "Log not found"),
}


CONTROL_ERRORS: tuple[type[Exception], ...] = (*STATUS_AND_TEXT, PrinterFailedError, PrinterObjectMissingError)


def http_error_of(error: Exception) -> HTTPException:
    if isinstance(error, PrinterFailedError):
        return HTTPException(error.status_code, error.text)
    if isinstance(error, PrinterObjectMissingError):
        return HTTPException(502, f"The printer did not report {error.name}.")
    status, text = STATUS_AND_TEXT[type(error)]
    return HTTPException(status, text)


@contextmanager
def control_errors() -> Iterator[None]:
    """Turn a control error raised inside the block into the response of the route."""
    try:
        yield
    except CONTROL_ERRORS as error:
        raise http_error_of(error) from error
