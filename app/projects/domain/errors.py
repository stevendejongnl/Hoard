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


class PrintNotLinkedError(Exception):
    """The print is not linked to this project, so its stats cannot be read again."""


class FileDownloadFailedError(Exception):
    """The printer did not give the file. The cause is kept for the log."""

    def __init__(self, cause: Exception) -> None:
        super().__init__(str(cause))
        self.cause = cause


class PrintReadFailedError(Exception):
    """The printer or the cost store did not give the print. The cause is kept for the log."""

    def __init__(self, cause: Exception) -> None:
        super().__init__(str(cause))
        self.cause = cause
