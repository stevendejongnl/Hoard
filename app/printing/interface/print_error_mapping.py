"""The HTTP answer for each reason why a request about a print cannot be done."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from app.printing.domain.print_errors import (
    CostsNotRecalculatedError,
    HistoryUnreachableError,
    InvalidJobIdError,
    JobNotFoundError,
    JobTimesMissingError,
    NoSpoolAssignedError,
    PhotoNotFoundError,
    PrintRequestError,
    SpoolNotFoundError,
)

ANSWERS: dict[type[PrintRequestError], tuple[int, str]] = {
    HistoryUnreachableError: (502, "The printer cannot be reached"),
    SpoolNotFoundError: (404, "Spool not found"),
    NoSpoolAssignedError: (400, "No spool assigned — assign a spool first"),
    CostsNotRecalculatedError: (502, "The costs could not be recalculated: try again when the printer answers"),
    JobNotFoundError: (404, "Job not found"),
    JobTimesMissingError: (422, "Job missing start_time / end_time"),
    InvalidJobIdError: (422, "Invalid job id"),
    PhotoNotFoundError: (404, "Photo not found"),
}


@contextmanager
def answer_print_errors() -> Iterator[None]:
    try:
        yield
    except PrintRequestError as error:
        status, detail = ANSWERS[type(error)]
        raise HTTPException(status, detail) from error
