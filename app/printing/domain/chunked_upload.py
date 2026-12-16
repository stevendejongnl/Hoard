"""The rules of an upload that is sent in parts."""

import re
from pathlib import PurePosixPath

from app.printing.domain.upload_limits import BYTES_PER_MEGABYTE, UploadLimits

ACCEPTED_SUFFIXES = (".gcode", ".g")
UPLOAD_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class RefusedUploadError(Exception):
    """The upload breaks a rule; the message is for the client."""


class UploadTooLargeError(Exception):
    """A part or the whole upload is over its limit; the message is for the client."""


def require_safe_filename(filename: str) -> str:
    safe = PurePosixPath(filename).name
    if safe != filename or "/" in filename or "\\" in filename or filename.startswith("."):
        raise RefusedUploadError("Invalid filename")
    if not safe.endswith(ACCEPTED_SUFFIXES):
        raise RefusedUploadError("Only .gcode and .g files are allowed")
    return safe


def check_chunk_position(chunk_index: int, total_chunks: int, limits: UploadLimits) -> None:
    if total_chunks < 1 or total_chunks > limits.max_chunks:
        raise RefusedUploadError(f"total_chunks must be 1-{limits.max_chunks}")
    if chunk_index < 0 or chunk_index >= total_chunks:
        raise RefusedUploadError("chunk_index out of range")


def check_chunk_size(size: int, limits: UploadLimits) -> None:
    if size > limits.max_chunk_bytes:
        raise UploadTooLargeError(f"Chunk exceeds {limits.max_chunk_bytes // BYTES_PER_MEGABYTE} MB limit")


def check_total_size(size: int, limits: UploadLimits) -> None:
    """With a limit set, the chunks that are here must add up to no more than it."""
    if limits.total_bytes and size > limits.total_bytes:
        raise UploadTooLargeError(f"Upload exceeds the limit of {limits.total_bytes // BYTES_PER_MEGABYTE} MB")
