"""The rules of G-code that is sent as text: its name, its size and its fingerprint."""

import hashlib
import re
from pathlib import PurePosixPath

MAX_TEXT_BYTES = 2 * 1024 * 1024
GCODE_SUFFIX = ".gcode"
SHA256_PATTERN = re.compile(r"[0-9a-fA-F]{64}")


def is_plain_gcode_name(name: str) -> bool:
    return (
        name.endswith(GCODE_SUFFIX)
        and name != GCODE_SUFFIX
        and PurePosixPath(name).name == name
        and "\\" not in name
        and not name.startswith(".")
    )


def fingerprint(content: bytes) -> str:
    """The SHA-256 of the bytes that are put on the printer, in lower case."""
    return hashlib.sha256(content).hexdigest()


class ChecksumMismatchError(Exception):
    def __init__(self, received: str, expected: str) -> None:
        super().__init__(f"{received} is not {expected}")
        self.received = received
        self.expected = expected
