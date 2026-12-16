"""Why a request about a print, its costs or its photos cannot be done."""


class PrintRequestError(Exception):
    pass


class HistoryUnreachableError(PrintRequestError):
    pass


class SpoolNotFoundError(PrintRequestError):
    pass


class NoSpoolAssignedError(PrintRequestError):
    pass


class CostsNotRecalculatedError(PrintRequestError):
    pass


class JobNotFoundError(PrintRequestError):
    pass


class JobTimesMissingError(PrintRequestError):
    pass


class InvalidJobIdError(PrintRequestError):
    def __str__(self) -> str:
        """The text that the log of a failed photo removal shows."""
        return "422: Invalid job id"


class PhotoNotFoundError(PrintRequestError):
    pass
