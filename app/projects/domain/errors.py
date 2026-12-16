"""What can go wrong with a project, in the words of the projects context. The interface maps each to a status."""


class ProjectNotFoundError(Exception):
    """The project does not exist."""


class ProjectFileNotFoundError(Exception):
    """The file is not a file of this project."""


class ProjectFileMissingError(Exception):
    """The file of the project is not on the disk any more."""


class ProjectLinkNotFoundError(Exception):
    """The link is not a link of this project."""


class ProjectPrintNotFoundError(Exception):
    """The print is not a print of this project."""


class NoProjectCoverError(Exception):
    """No cover image is stored for the project."""


class NotAGcodeFileError(Exception):
    """Only a gcode file can be added by name."""


class GcodeStaysOnPrinterError(Exception):
    """A gcode file stays on the printer, so it is not copied into the project."""


class CoverImageTypeError(Exception):
    """A cover must be an image of a known type."""
