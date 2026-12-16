"""The line to the printer over Moonraker: a failure becomes the error that explains it to the person who asked."""

import httpx
import pytest

from app.control.composition import MoonrakerPrinterLine
from app.control.domain.errors import PrinterFailedError
from app.control.interface.printer_errors import UNREACHABLE_TEXT
from tests.route_fakes import FakeMoonraker


async def test_asking_gives_the_answer_of_the_printer():
    line = MoonrakerPrinterLine(FakeMoonraker({"/printer/info": {"state": "ready"}}))
    assert await line.ask("/printer/info") == {"state": "ready"}


async def test_a_printer_that_cannot_be_reached_is_a_failed_request_with_the_fixed_text():
    moonraker = FakeMoonraker({"/printer/info": httpx.ConnectError("refused")})
    with pytest.raises(PrinterFailedError) as failure:
        await MoonrakerPrinterLine(moonraker).ask("/printer/info")
    assert (failure.value.status_code, failure.value.text) == (502, UNREACHABLE_TEXT)


async def test_trying_gives_nothing_when_the_printer_fails():
    moonraker = FakeMoonraker({"/printer/info": RuntimeError("no")})
    assert await MoonrakerPrinterLine(moonraker).try_ask("/printer/info") is None


async def test_a_command_that_the_printer_refuses_is_a_failed_request():
    moonraker = FakeMoonraker()
    moonraker.failure = RuntimeError("klipper is not ready")
    with pytest.raises(PrinterFailedError) as failure:
        await MoonrakerPrinterLine(moonraker).command("/printer/restart")
    assert (failure.value.status_code, failure.value.text) == (502, "klipper is not ready")


async def test_a_command_is_posted_with_its_data():
    moonraker = FakeMoonraker()
    await MoonrakerPrinterLine(moonraker).command("/printer/gcode/script", script="G28")
    assert moonraker.posted == [("/printer/gcode/script", {"script": "G28"})]


async def test_a_log_is_read_from_the_printer():
    moonraker = FakeMoonraker()
    moonraker.logs = {"klippy": b"text"}
    assert await MoonrakerPrinterLine(moonraker).download_log("klippy") == b"text"


async def test_a_log_the_printer_does_not_give_is_explained():
    moonraker = FakeMoonraker()
    moonraker.failure = httpx.ConnectError("refused")
    with pytest.raises(PrinterFailedError) as failure:
        await MoonrakerPrinterLine(moonraker).download_log("klippy")
    assert (failure.value.status_code, failure.value.text) == (502, UNREACHABLE_TEXT)


def test_the_address_of_the_line_is_the_address_of_the_printer():
    assert MoonrakerPrinterLine(FakeMoonraker()).address == "http://printer.test"
