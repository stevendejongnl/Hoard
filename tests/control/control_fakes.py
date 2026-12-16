"""A clock and a sleep that belong together: sleeping moves the clock, and a person may answer while it sleeps."""

from collections.abc import Awaitable, Callable
from typing import Any

from app.control.contracts import ControlAccess
from app.control.domain.errors import PrinterFailedError


class PassingTime:
    def __init__(self, answer: Callable[[], Awaitable[None]] | None = None) -> None:
        self.now = 1000.0
        self.slept: list[float] = []
        self.answer = answer

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds
        answer, self.answer = self.answer, None
        if answer:
            await answer()

    def access(self) -> ControlAccess:
        return ControlAccess(clock=self.clock, sleep=self.sleep)


class FakePrinterLine:
    """Answers `ask` from a table of path -> answer; an answer that is an Exception becomes a failed request."""

    def __init__(self, answers: dict[str, Any] | None = None) -> None:
        self.answers = answers or {}
        self.asked: list[tuple[str, dict[str, Any]]] = []
        self.commanded: list[tuple[str, dict[str, Any]]] = []
        self.command_failure: PrinterFailedError | None = None

    async def ask(self, path: str, **params: Any) -> Any:
        self.asked.append((path, params))
        answer = self.answers.get(path, {})
        if isinstance(answer, Exception):
            raise PrinterFailedError(502, str(answer))
        return answer

    async def try_ask(self, path: str, **params: Any) -> Any | None:
        self.asked.append((path, params))
        answer = self.answers.get(path, {})
        return None if isinstance(answer, Exception) else answer

    async def command(self, path: str, **data: Any) -> None:
        self.commanded.append((path, data))
        if self.command_failure:
            raise self.command_failure

    async def explain(self, failure: Exception) -> PrinterFailedError:
        return PrinterFailedError(502, str(failure))


class FakeRestartNotes:
    def __init__(self) -> None:
        self.notes = 0

    def note_expected_restart(self) -> None:
        self.notes += 1
