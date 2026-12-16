"""The rules of the files and the cover of a project: what is added by name, what is stored, and how stored files are
named. The gcode of a project lives on the printer."""

import re
from pathlib import PurePath

from app.projects.domain.errors import CoverImageTypeError, GcodeStaysOnPrinterError, NotAGcodeFileError

GCODE_TYPE = "gcode"
COVER_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def file_type_of(filename: str) -> str:
    return PurePath(filename).suffix.lstrip(".").lower() or "file"


def require_gcode_by_name(file_type: str) -> None:
    if file_type != GCODE_TYPE:
        raise NotAGcodeFileError


def require_importable(file_type: str) -> None:
    if file_type == GCODE_TYPE:
        raise GcodeStaysOnPrinterError


def is_stored_on_disk(file_type: str) -> bool:
    return file_type != GCODE_TYPE


def stored_upload_name(token: str, original_name: str | None) -> str:
    base_name = re.split(r"[\\/]", original_name or "")[-1] or "file"
    return f"{token}_{base_name}"


def require_cover_image(filename: str) -> None:
    if PurePath(filename).suffix.lower() not in COVER_EXTENSIONS:
        raise CoverImageTypeError


def cover_pattern(project_id: int) -> str:
    return f"cover_{project_id}_*"


def cover_file_name(project_id: int, version: str, extension: str) -> str:
    return f"cover_{project_id}_{version}{extension.lower()}"


def cover_url(project_id: int, version: str) -> str:
    return f"/api/projects/{project_id}/cover?v={version}"
