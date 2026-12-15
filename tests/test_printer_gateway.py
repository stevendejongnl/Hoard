"""The one way a route asks the printer something or gives it a command, and how a failure is explained."""

from typing import Any

import pytest
from fastapi import HTTPException

from app.routes.printer_gateway import ask_printer, command_printer


class FakeMoonraker:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    async def get(self, path: str, **params: Any) -> Any:
        self.calls.append(("get", path, params))
        if self.failure:
            raise self.failure
        return {"answer": path}

    async def post(self, path: str, **data: Any) -> Any:
        self.calls.append(("post", path, data))
        if self.failure:
            raise self.failure
        return {}


async def test_asking_the_printer_gives_back_its_answer():
    moonraker = FakeMoonraker()
    assert await ask_printer(moonraker, "/printer/info", heater="x") == {"answer": "/printer/info"}
    assert moonraker.calls == [("get", "/printer/info", {"heater": "x"})]


async def test_a_command_is_posted_with_its_data_and_gives_nothing_back():
    moonraker = FakeMoonraker()
    assert await command_printer(moonraker, "/printer/gcode/script", script="G28") is None
    assert moonraker.calls == [("post", "/printer/gcode/script", {"script": "G28"})]


async def test_a_question_that_fails_is_explained_for_the_person_who_asked():
    with pytest.raises(HTTPException) as caught:
        await ask_printer(FakeMoonraker(ConnectionError("down")), "/printer/info")
    assert (caught.value.status_code, caught.value.detail) == (502, "down")


async def test_a_command_that_fails_is_explained_for_the_person_who_asked():
    with pytest.raises(HTTPException) as caught:
        await command_printer(FakeMoonraker(ValueError("no")), "/printer/emergency_stop")
    assert (caught.value.status_code, caught.value.detail) == (502, "no")
