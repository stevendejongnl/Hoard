"""The limits of an upload that is sent in parts, worked out from the settings."""

from dataclasses import dataclass
from typing import Any

BYTES_PER_MEGABYTE = 1024 * 1024
# What a part may be over its size, for the overhead of the request around it.
PART_OVERHEAD_BYTES = 5 * BYTES_PER_MEGABYTE
# With no limit set, an upload may still not be endless: this is the ceiling that the number of parts follows.
SANITY_CEILING_BYTES = 100 * 1024 * BYTES_PER_MEGABYTE


@dataclass(frozen=True)
class UploadLimits:
    total_bytes: int
    """The most that all parts add up to; 0 is no limit."""
    chunk_bytes: int
    max_chunk_bytes: int
    max_chunks: int

    @classmethod
    def from_settings(cls, settings: Any) -> "UploadLimits":
        total_bytes = settings.max_upload_megabytes * BYTES_PER_MEGABYTE
        chunk_bytes = settings.upload_chunk_megabytes * BYTES_PER_MEGABYTE
        ceiling_bytes = max(SANITY_CEILING_BYTES, total_bytes)
        return cls(
            total_bytes=total_bytes,
            chunk_bytes=chunk_bytes,
            max_chunk_bytes=chunk_bytes + PART_OVERHEAD_BYTES,
            max_chunks=-(-ceiling_bytes // chunk_bytes),
        )
