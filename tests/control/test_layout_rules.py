import pytest

from app.control.domain.layout import CARD_KEYS, DEVICES, MAX_SPAN, find_layout_problem


def test_the_devices_and_the_limits_of_a_layout():
    assert DEVICES == ("desktop", "phone")
    assert MAX_SPAN == 3
    assert "camera" in CARD_KEYS


def test_a_layout_that_makes_sense_has_no_problem():
    assert find_layout_problem(["move", "camera"], {"camera": 2}, ["console"]) is None


@pytest.mark.parametrize(
    ("order", "spans", "hidden", "problem"),
    [
        (["nope"], {}, [], "Unknown card: nope"),
        ([], {"nope": 2}, [], "Unknown card: nope"),
        ([], {}, ["nope"], "Unknown card: nope"),
        (["move", "move"], {}, [], "A card is named twice"),
        ([], {}, ["move", "move"], "A card is named twice"),
        (["move"], {}, ["move"], "A card cannot be both shown and hidden"),
        ([], {"move": 4}, [], "A card spans 1 to 3 columns"),
        ([], {"move": 0}, [], "A card spans 1 to 3 columns"),
    ],
)
def test_a_layout_that_makes_no_sense_has_the_problem_named(order, spans, hidden, problem):
    assert find_layout_problem(order, spans, hidden) == problem
