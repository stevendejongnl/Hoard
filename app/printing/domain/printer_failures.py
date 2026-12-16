"""What went wrong between the app and the file library of the printer."""


class PrinterFileMissingError(Exception):
    """The printer answered that it has no such file."""


class PrinterStepFailedError(Exception):
    """A step that asks the printer failed; `cause` is what the printer client raised."""

    def __init__(self, cause: Exception) -> None:
        super().__init__(str(cause))
        self.cause = cause


class FileDownloadFailedError(PrinterStepFailedError):
    pass


class GcodeDownloadFailedError(PrinterStepFailedError):
    pass


class ReuploadFailedError(PrinterStepFailedError):
    pass


class AssembledUploadFailedError(PrinterStepFailedError):
    pass


class ThumbnailRenderFailedError(PrinterStepFailedError):
    pass
