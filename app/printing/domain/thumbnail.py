"""A thumbnail of a file, and why there is none."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CachedThumbnail:
    """What was found for a file; `image` is None when the file is known to have no thumbnail."""

    image: bytes | None


@dataclass(frozen=True)
class Thumbnail:
    image: bytes
    media_type: str = "image/png"


class ThumbnailNotFoundError(Exception):
    """The printer answered that there is no thumbnail to give."""


class ThumbnailReadFailedError(Exception):
    """The printer could not be asked: unlike a file without a thumbnail, this must not be remembered."""


def pick_largest(thumbnails: list[dict]) -> dict:
    return max(thumbnails, key=lambda thumbnail: thumbnail.get("width", 0) * thumbnail.get("height", 0))


def guess_media_type(image: bytes) -> str:
    return "image/jpeg" if image[:2] == b"\xff\xd8" else "image/png"
