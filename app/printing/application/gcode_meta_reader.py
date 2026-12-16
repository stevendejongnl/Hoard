"""Reads the metadata of a file from the printer and from the file itself."""

import logging
from typing import Any

from app.printing.application.ports import PrinterFiles
from app.printing.domain.gcode_metadata import map_moonraker_meta, parse_custom_meta, parse_gcode_header

log = logging.getLogger(__name__)


async def extract_gcode_meta(filename: str, moonraker: PrinterFiles) -> dict[str, Any]:
    """Extract gcode metadata for a file.

    Priority (highest wins): custom '; meta:' comments > gcode header > Moonraker metadata.
    Returns empty dict if all sources fail.
    """
    meta: dict[str, Any] = {}

    # Moonraker metadata as baseline (lowest priority)
    try:
        moonraker_data = await moonraker.get_file_metadata(filename)
        meta.update(map_moonraker_meta(moonraker_data))
    except Exception as exc:
        log.debug("gcode_meta: moonraker metadata failed for %s: %s", filename, exc)

    # Gcode header parsing — overrides Moonraker where present
    try:
        gcode_bytes = await moonraker.download_file_partial(filename, size=65536)
        header_meta = parse_gcode_header(gcode_bytes)
        meta.update(header_meta)
        # Custom '; meta:' comments have highest priority
        custom = parse_custom_meta(gcode_bytes)
        meta.update(custom)
    except Exception as exc:
        log.debug("gcode_meta: gcode header parse failed for %s: %s", filename, exc)

    return meta
