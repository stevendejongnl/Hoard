"""The thumbnail comments in a G-code file."""

import base64
import io
import re


def has_thumbnails(gcode_bytes: bytes) -> bool:
    return b"; thumbnail begin" in gcode_bytes[:8192]


def extract_thumbnail_png(gcode_bytes: bytes, prefer_size: int = 300) -> bytes | None:
    """Parse embedded thumbnail comments and return image bytes closest to prefer_size.
    Supports: Cura/PrusaSlicer (PNG), OrcaSlicer/BambuStudio (JPEG/PNG), \r\n line endings.
    """
    # Only scan first 128 KB — thumbnails are at the top; large 300x300 PNGs can be 50-80 KB base64
    header = gcode_bytes[:131072].decode("ascii", errors="ignore")

    # Matches both "thumbnail" (Cura/Prusa PNG) and "thumbnail_JPG" (Orca JPEG)
    # Handle \r\n and \n line endings
    pattern = re.compile(
        r"; thumbnail(?:_JPG)? begin (\d+)x(\d+) \d+\r?\n(.*?); thumbnail(?:_JPG)? end",
        re.DOTALL,
    )
    best: tuple[int, bytes] | None = None
    for match in pattern.finditer(header):
        width = int(match.group(1))
        raw = match.group(3)
        encoded = "".join(line.lstrip("; ").rstrip("\r\n") for line in raw.splitlines())
        try:
            data = base64.b64decode(encoded)
        except Exception:
            continue
        if best is None or abs(width - prefer_size) < abs(best[0] - prefer_size):
            best = (width, data)
    return best[1] if best else None


def inject_thumbnails(
    gcode_bytes: bytes,
    thumbnails: list[tuple[int, int, bytes]],
) -> bytes:
    """Prepend Cura-format thumbnail comments to gcode bytes."""
    output = io.StringIO()
    for width, height, png in thumbnails:
        encoded = base64.b64encode(png).decode("ascii")
        output.write(f"; thumbnail begin {width}x{height} {len(encoded)}\n")
        for offset in range(0, len(encoded), 78):
            output.write(f"; {encoded[offset : offset + 78]}\n")
        output.write("; thumbnail end\n;\n")
    return output.getvalue().encode("ascii") + gcode_bytes
