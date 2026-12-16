"""Starts and shuts down everything the printer needs, one step after the other.

The steps are the switches of the printer's `requires` chain. Starting waits until what a switch powers is ready.
Shutting down switches the printer off, halts the computers behind the switches and only then cuts their power.
The printer is not left to cool down first: it goes on cooling without power.
"""

from dataclasses import dataclass

from app.power.domain.switches import SwitchDefinition

STARTING = "starting"
SHUTTING_DOWN = "shutting_down"
POLL_SECONDS = 2.0
# Moonraker goes away before the computer has written everything to its disk.
HALT_SETTLE_SECONDS = 15.0
POWER_CYCLE_SECONDS = 5.0
SILENT_ANSWERS_MEANING_GONE = 3
MOONRAKER_PROBE_PATH = "/server/info"
HOST_SHUTDOWN_PATH = "/machine/shutdown"


class SequenceBusyError(Exception):
    """The other sequence is running."""


class PrintRunningError(Exception):
    def __init__(self) -> None:
        super().__init__("A print is running")


class StepFailedError(Exception):
    """A step did not finish: the sequence stops there."""


@dataclass
class Run:
    kind: str
    started_at: float
    step_key: str | None = None
    finished_at: float | None = None
    error: str = ""


def find_chain(definitions: list[SwitchDefinition]) -> list[SwitchDefinition]:
    """What the printer needs, from the first switch to the printer itself."""
    by_key = {definition.key: definition for definition in definitions}
    current: SwitchDefinition | None = next(definition for definition in definitions if definition.is_printer)
    chain: list[SwitchDefinition] = []
    while current is not None:
        chain.insert(0, current)
        current = by_key.get(current.requires) if current.requires else None
    return chain


def describe_duration(seconds: float) -> str:
    return f"{seconds / 60:g} min"
