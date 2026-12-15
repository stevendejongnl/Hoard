from typing import Any

import httpx
import pytest

from app.moonraker_connection import PrinterUnreachableError
from app.system_readings import read_host


class FakeMoonraker:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure

    async def get(self, path: str, **params: Any) -> dict[str, Any]:
        if self.failure is not None:
            raise self.failure
        return {"objects": [], "system_info": {}}


@pytest.mark.parametrize("failure", [PrinterUnreachableError(), httpx.ConnectError("down")])
async def test_a_host_that_does_not_answer_is_not_reachable(failure: Exception):
    readings = await read_host(FakeMoonraker(failure))
    assert readings["reachable"] is False


async def test_a_programming_error_is_not_reported_as_an_unreachable_host():
    with pytest.raises(KeyError):
        await read_host(FakeMoonraker(KeyError("system_info")))
