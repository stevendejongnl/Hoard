"""The bodies of the project routes."""

from pydantic import BaseModel, field_validator, model_validator

from app.projects.domain.errors import NotAGcodeFileError
from app.projects.domain.files import require_gcode_by_name


class ProjectCreate(BaseModel):
    name: str


class ProjectUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None


class FileAdd(BaseModel):
    """A file added by name: only a gcode file on the printer. Other files come in through an upload or an import."""

    type: str
    filename: str
    label: str | None = None

    @field_validator("type")
    @classmethod
    def require_gcode(cls, value: str) -> str:
        try:
            require_gcode_by_name(value)
        except NotAGcodeFileError as exc:
            raise ValueError("Only a gcode file can be added by name; upload other files") from exc
        return value


class LinkAdd(BaseModel):
    url: str
    label: str | None = None


class PrintLink(BaseModel):
    job_id: str
    project_file_id: int | None = None


class CoverSet(BaseModel):
    """The cover is an image file on the printer (Hoard keeps a copy) or the address of an image."""

    filename: str | None = None
    url: str | None = None

    @model_validator(mode="after")
    def require_one_source(self) -> "CoverSet":
        if (self.filename is None) == (self.url is None):
            raise ValueError("Give either a filename or a url, not both")
        return self


class FileImport(BaseModel):
    filename: str
    label: str | None = None
