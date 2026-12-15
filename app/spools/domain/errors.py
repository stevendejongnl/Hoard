"""The errors of the database that callers may handle, so no caller needs the SQL driver."""


class DuplicateSpoolTagError(Exception):
    """Another spool already has this tag."""


class SpoolTagNotFoundError(Exception):
    """No spool has this tag."""


class SpoolNotFoundError(Exception):
    """There is no spool with this id."""


class SpoolInUseError(Exception):
    """The spool has linked prints, so it cannot be deleted."""
