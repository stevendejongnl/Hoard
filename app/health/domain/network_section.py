"""The section about the network interfaces."""

from typing import Any

from app.health.domain.section_rows import Row, Section, create_section
from app.health.domain.value_formats import format_bytes


def address_rows(interfaces: dict[str, Any]) -> list[Row]:
    rows: list[Row] = []
    for name, interface in interfaces.items():
        addresses = ", ".join(item.get("address", "") for item in interface.get("ip_addresses", []))
        rows.append((f"{name}_address", f"{name} address", addresses))
    return rows


def traffic_rows(interfaces: dict[str, Any]) -> list[Row]:
    rows: list[Row] = []
    for name, traffic in interfaces.items():
        rows.append((f"{name}_received", f"{name} received", format_bytes(traffic.get("rx_bytes"))))
        rows.append((f"{name}_sent", f"{name} sent", format_bytes(traffic.get("tx_bytes"))))
    return rows


def build_network(readings: dict[str, Any]) -> Section | None:
    addresses = address_rows(readings.get("system_info", {}).get("network", {}))
    traffic = traffic_rows(readings.get("proc_stats", {}).get("network", {}))
    return create_section("network", "Network", [*addresses, *traffic])
