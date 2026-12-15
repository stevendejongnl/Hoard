import pytest

from app.chained_detector import ChainedDetector
from app.detectors import Detection, DetectorUnavailableError


class FakeDetector:
    def __init__(self, score: float | None) -> None:
        self.score = score
        self.asked = 0

    async def detect(self, snapshot_url: str) -> list[Detection]:
        self.asked += 1
        if self.score is None:
            raise DetectorUnavailableError("down")
        return [Detection("failure", self.score, None)]


def make_chain(local: float | None, judge: float | None) -> tuple[ChainedDetector, FakeDetector, FakeDetector]:
    first, second = FakeDetector(local), FakeDetector(judge)
    return ChainedDetector(first, second, low=0.3, high=0.7), first, second


@pytest.mark.parametrize("score", [0.1, 0.29, 0.71, 0.9])
async def test_a_clear_score_of_the_first_detector_is_kept_and_the_second_is_not_asked(score: float):
    chain, _, second = make_chain(score, 0.5)
    [detection] = await chain.detect("http://camera/frame")
    assert detection.score == score
    assert second.asked == 0


async def test_a_score_in_the_borderline_band_is_judged_by_the_second_detector():
    chain, _, second = make_chain(0.5, 0.95)
    [detection] = await chain.detect("http://camera/frame")
    assert detection.score == 0.95
    assert second.asked == 1


@pytest.mark.parametrize("score", [0.3, 0.7])
async def test_the_edges_of_the_band_count_as_borderline(score: float):
    chain, _, second = make_chain(score, 0.2)
    [detection] = await chain.detect("http://camera/frame")
    assert detection.score == 0.2
    assert second.asked == 1


async def test_a_first_detector_that_sees_nothing_is_a_clear_score_below_the_band():
    class SeesNothing:
        async def detect(self, snapshot_url: str) -> list[Detection]:
            return []

    second = FakeDetector(0.9)
    chain = ChainedDetector(SeesNothing(), second, low=0.3, high=0.7)
    assert await chain.detect("http://camera/frame") == []
    assert second.asked == 0


async def test_a_second_detector_that_is_down_leaves_the_score_of_the_first():
    chain, _, _ = make_chain(0.5, None)
    [detection] = await chain.detect("http://camera/frame")
    assert detection.score == 0.5


async def test_a_first_detector_that_is_down_hands_the_frame_to_the_second():
    chain, _, _ = make_chain(None, 0.8)
    [detection] = await chain.detect("http://camera/frame")
    assert detection.score == 0.8


async def test_both_detectors_down_means_unavailable():
    chain, _, _ = make_chain(None, None)
    with pytest.raises(DetectorUnavailableError):
        await chain.detect("http://camera/frame")
