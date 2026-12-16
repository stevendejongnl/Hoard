"""The names of the photos of a print, which must stay in the folder of their job."""

from pathlib import Path


def is_single_path_part(value: str) -> bool:
    """A name that stays in its folder: no separator, no dot segment, no NUL."""
    return value not in ("", ".", "..") and not any(character in value for character in "/\\\0")


def name_uploaded_photo(original_name: str | None, uploaded_at: float) -> str:
    safe_name = Path(original_name or "photo.jpg").name
    return f"{int(uploaded_at)}_{safe_name}"
