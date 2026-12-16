from typing import Any

import httpx
import pytest

from app.health.application.host_reader import read_host
from app.health.infrastructure.moonraker_host_readings import MoonrakerHostReadings
from app.platform.moonraker.circuit_breaker import PrinterUnreachableError


class FakeMoonraker:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.asked: list[tuple[str, dict[str, Any]]] = []

    async def get(self, path: str, **params: Any) -> dict[str, Any]:
        self.asked.append((path, params))
        if self.failure is not None:
            raise self.failure
        return {"objects": [], "system_info": {}}


async def test_an_answer_of_the_host_is_handed_on_with_the_path_and_parameters_of_the_question():
    moonraker = FakeMoonraker()
    answer = await MoonrakerHostReadings(moonraker).read("/printer/objects/query", mcu="")
    assert answer == {"objects": [], "system_info": {}}
    assert moonraker.asked == [("/printer/objects/query", {"mcu": ""})]


@pytest.mark.parametrize("failure", [PrinterUnreachableError(), httpx.ConnectError("down")])
async def test_a_host_that_does_not_answer_is_not_reachable(failure: Exception):
    readings = await read_host(MoonrakerHostReadings(FakeMoonraker(failure)))
    assert readings["reachable"] is False


async def test_a_programming_error_is_not_reported_as_an_unreachable_host():
    with pytest.raises(KeyError):
        await read_host(MoonrakerHostReadings(FakeMoonraker(KeyError("system_info"))))
