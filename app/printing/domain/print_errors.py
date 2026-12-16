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
    pass


class PhotoNotFoundError(PrintRequestError):
    pass
