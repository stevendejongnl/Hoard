"""The errors of the database that callers may handle, so no caller needs the SQL driver."""


class DuplicateSpoolTagError(Exception):
    """Another spool already has this tag."""
