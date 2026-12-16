"""The section about the services of the host."""

from typing import Any

from app.health.domain.section_rows import Section, create_section


def describe_service(state: dict[str, Any]) -> str:
    return f"{state.get('active_state', 'unknown')} ({state.get('sub_state', 'unknown')})"


def build_services(readings: dict[str, Any]) -> Section | None:
    states = readings.get("system_info", {}).get("service_state", {})
    return create_section(
        "services", "Services", [(name, name, describe_service(state)) for name, state in states.items()]
    )
