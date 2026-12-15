"""The conversion of a client-chosen file name to a relative path that stays inside its root."""

EMPTY_FILE_NAME_MESSAGE = "The file name is empty after conversion"


class EmptyFileNameError(ValueError):
    def __init__(self) -> None:
        super().__init__(EMPTY_FILE_NAME_MESSAGE)


def is_usable_part(part: str) -> bool:
    return part not in ("", ".", "..")


def convert_file_name(name: str) -> str:
    """Turn backslashes into slashes and drop empty, '.' and '..' parts, so the path cannot leave its root."""
    parts = [part for part in name.replace("\\", "/").split("/") if is_usable_part(part)]
    if not parts:
        raise EmptyFileNameError
    return "/".join(parts)
