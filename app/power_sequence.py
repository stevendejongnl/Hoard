"""Starts and shuts down everything the printer needs, one step after the other.

The steps are the switches of the printer's `requires` chain. Starting waits until what a switch powers is ready.
Shutting down switches the printer off, halts the computers behind the switches and only then cuts their power.
The printer is not left to cool down first: it goes on cooling without power.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.auto_power_off import BUSY_PRINT_STATES
from app.switches import READY_BY_KLIPPER, READY_BY_MOONRAKER, SHUT_DOWN_HOST, SwitchDefinition, find_dependents

log = logging.getLogger(__name__)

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


class PowerSequence:
    def __init__(
        self,
        read_definitions: Callable[[], list[SwitchDefinition]],
        *,
        switches: Any,
        klipper: Any,
        printer_power: Any,
        read_print_state: Callable[[], str],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._read_definitions = read_definitions
        self._switches = switches
        self._klipper = klipper
        self._printer_power = printer_power
        self._read_print_state = read_print_state
        self._sleep = sleep
        self._clock = clock
        self._run: Run | None = None
        self._task: asyncio.Task[None] | None = None
        # computers that were told to shut down and still have power
        self._halted: set[str] = set()

    # ── Commands ──────────────────────────────────────────────────────────────

    def start(self) -> None:
        self._begin(STARTING, self._start_chain)

    def shut_down(self) -> None:
        self._begin(SHUTTING_DOWN, self._shut_down_chain)

    async def check_may_shut_down(self) -> None:
        if await self._is_printing():
            raise PrintRunningError

    async def stop(self) -> None:
        """Leaves everything as it is now."""
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self._run, self._task = None, None

    async def wait(self) -> None:
        if self._task:
            await self._task

    def _is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def _begin(self, kind: str, work: Callable[[Run], Awaitable[None]]) -> None:
        if self._is_running():
            if self._run and self._run.kind == kind:
                return
            raise SequenceBusyError("Stop the sequence that is running first")
        self._run = Run(kind, self._clock())
        self._task = asyncio.create_task(self._perform(self._run, work))

    async def _perform(self, run: Run, work: Callable[[Run], Awaitable[None]]) -> None:
        try:
            await work(run)
        except Exception as exc:
            log.warning("Power sequence %s failed: %s", run.kind, exc)
            run.error = str(exc) or type(exc).__name__
        run.finished_at = self._clock()

    # ── Starting ──────────────────────────────────────────────────────────────

    async def _start_chain(self, run: Run) -> None:
        for definition in find_chain(self._read_definitions()):
            run.step_key = definition.key
            await self._start_step(definition)

    async def _start_step(self, definition: SwitchDefinition) -> None:
        if definition.key in self._halted:
            await self._cut_halted_power(definition)
        if await self._switches.state(definition) != "on":
            await self._switches.turn_on(definition)
        await self._wait_until(
            lambda: self._has_come_up(definition), definition.timeout_seconds, self._not_ready_message(definition)
        )

    async def _cut_halted_power(self, definition: SwitchDefinition) -> None:
        """A halted computer starts again only after its power has been away."""
        if await self._switches.state(definition) == "on":
            await self._switches.turn_off(definition)
            await self._sleep(POWER_CYCLE_SECONDS)
        self._halted.discard(definition.key)

    async def _has_come_up(self, definition: SwitchDefinition) -> bool:
        if definition.ready == READY_BY_KLIPPER:
            return await self._printer_power.wait_until_ready()
        return await self._is_ready(definition)

    def _not_ready_message(self, definition: SwitchDefinition) -> str:
        waited = describe_duration(definition.timeout_seconds)
        if definition.ready == READY_BY_MOONRAKER:
            return f"no answer from Moonraker after {waited}"
        if definition.ready == READY_BY_KLIPPER:
            return f"Klipper was not ready after {waited}"
        return f"did not switch on after {waited}"

    async def _wait_until(self, check: Callable[[], Awaitable[bool]], timeout: float, message: str) -> None:
        deadline = self._clock() + timeout
        while not await check():
            if self._clock() >= deadline:
                raise StepFailedError(message)
            await self._sleep(POLL_SECONDS)

    # ── Shutting down ─────────────────────────────────────────────────────────

    async def _shut_down_chain(self, run: Run) -> None:
        definitions = self._read_definitions()
        chain = find_chain(definitions)
        await self._cut_printer(run, chain[-1])
        for definition in reversed(chain):
            if definition.shutdown == SHUT_DOWN_HOST:
                await self._halt_host(run, definition)
        await self._cut_all(run, definitions, chain[0])

    async def _cut_printer(self, run: Run, printer: SwitchDefinition) -> None:
        run.step_key = printer.key
        if await self._switches.state(printer) == "off":
            return
        await self._switches.turn_off(printer)
        self._printer_power.note_power_cut()

    async def _halt_host(self, run: Run, definition: SwitchDefinition) -> None:
        run.step_key = definition.key
        state = await self._read_known_state(definition)
        if state != "on" or definition.key in self._halted:
            return
        await self._klipper.post(HOST_SHUTDOWN_PATH)
        self._halted.add(definition.key)
        await self._wait_until_gone(definition)
        await self._sleep(HALT_SETTLE_SECONDS)

    async def _read_known_state(self, definition: SwitchDefinition) -> str:
        """The state of a switch, or a failed step when it cannot be read, so a Pi is never cut without a halt."""
        state = await self._switches.state(definition)
        if state == "unknown" and definition.shutdown == SHUT_DOWN_HOST:
            raise StepFailedError(f"The state of {definition.label} could not be read")
        return state

    async def _wait_until_gone(self, definition: SwitchDefinition) -> None:
        silent_answers = 0

        async def is_gone() -> bool:
            nonlocal silent_answers
            silent_answers = 0 if await self._moonraker_answers() else silent_answers + 1
            return silent_answers >= SILENT_ANSWERS_MEANING_GONE

        waited = describe_duration(definition.timeout_seconds)
        try:
            await self._wait_until(is_gone, definition.timeout_seconds, f"Moonraker still answered after {waited}")
        except StepFailedError:
            self._halted.discard(definition.key)
            raise

    async def _cut_all(self, run: Run, definitions: list[SwitchDefinition], first: SwitchDefinition) -> None:
        """The first switch and all that needs it, what needs another before what it needs."""
        for definition in [*find_dependents(definitions, first.key), first]:
            run.step_key = definition.key
            if await self._read_known_state(definition) == "off":
                continue
            await self._switches.turn_off(definition)
            self._halted.discard(definition.key)

    # ── What it looks like now ────────────────────────────────────────────────

    async def describe(self) -> dict[str, Any]:
        chain = find_chain(self._read_definitions())
        await self._forget_overtaken_failure(chain)
        steps = await asyncio.gather(*(self._describe_step(definition) for definition in chain))
        all_ready = all(step["state"] == "ready" for step in steps)
        phase = await self._phase(all_ready)
        return {
            "phase": phase,
            "elapsed_seconds": self._elapsed_seconds(),
            "started_in_seconds": self._started_in_seconds() if phase == "ready" else None,
            "error": self._run.error if self._run else "",
            "failed_run": self._run.kind if self._run and self._run.error else None,
            "steps": steps,
        }

    async def _forget_overtaken_failure(self, chain: list[SwitchDefinition]) -> None:
        """A failure no longer counts once everything is ready after all."""
        if self._is_running() or not (self._run and self._run.error):
            return
        for definition in chain:
            if await self._switches.state(definition) != "on" or not await self._is_ready(definition):
                return
        self._run = None

    async def _describe_step(self, definition: SwitchDefinition) -> dict[str, Any]:
        switch = await self._switches.state(definition)
        return {
            "key": definition.key,
            "label": definition.label,
            "wait": definition.ready,
            "shuts_down_host": definition.shutdown == SHUT_DOWN_HOST,
            "switch": switch,
            "state": await self._step_state(definition, switch),
        }

    async def _step_state(self, definition: SwitchDefinition, switch: str) -> str:
        run = self._run
        if run and run.step_key == definition.key:
            if run.error:
                return "failed"
            if self._is_running():
                return "waiting" if run.kind == STARTING else SHUTTING_DOWN
        if switch != "on":
            return "off"
        return "ready" if await self._is_ready(definition) else "on"

    async def _phase(self, all_ready: bool) -> str:
        if self._run and self._is_running():
            return self._run.kind
        if self._run and self._run.error:
            return "failed"
        if await self._is_printing():
            return "printing"
        return "ready" if all_ready else "standby"

    def _elapsed_seconds(self) -> int | None:
        if not (self._run and self._is_running()):
            return None
        return int(self._clock() - self._run.started_at)

    def _started_in_seconds(self) -> int | None:
        run = self._run
        if not run or run.kind != STARTING or run.finished_at is None:
            return None
        return int(run.finished_at - run.started_at)

    async def _is_ready(self, definition: SwitchDefinition) -> bool:
        if definition.ready == READY_BY_MOONRAKER:
            return await self._moonraker_answers()
        if definition.ready == READY_BY_KLIPPER:
            return await self._klipper_is_ready()
        return await self._switches.state(definition) == "on"

    async def _moonraker_answers(self) -> bool:
        try:
            await self._klipper.get(MOONRAKER_PROBE_PATH)
        except Exception:
            return False
        return True

    async def _klipper_is_ready(self) -> bool:
        try:
            return (await self._klipper.get(MOONRAKER_PROBE_PATH))["klippy_state"] == "ready"
        except Exception:
            return False

    async def _is_printing(self) -> bool:
        """The last print state counts only while the printer has power."""
        if self._read_print_state() not in BUSY_PRINT_STATES:
            return False
        printer = find_chain(self._read_definitions())[-1]
        return await self._switches.state(printer) != "off"
