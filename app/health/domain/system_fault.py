"""One thing that is wrong on the printer's host."""

from typing import Any

Fault = dict[str, Any]


def create_fault(key: str, severity: str, source: str, title: str, detail: str = "") -> Fault:
    return {"key": key, "severity": severity, "source": source, "title": title, "detail": detail}
