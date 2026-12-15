"""The chosen backend decides which detectors are built."""

from types import SimpleNamespace

from app.chained_detector import ChainedDetector
from app.detection_backends import build_detector
from app.obico_detector import ObicoDetector
from app.vision_detector import VisionDetector


def settings_for(backend: str, detector_url: str = "http://ml", vision_api_key: str = "key") -> SimpleNamespace:
    return SimpleNamespace(
        detector_backend=backend,
        detector_url=detector_url,
        detector_token="token",
        vision_api_key=vision_api_key,
        vision_model="model",
        vision_base_url="http://vision",
        chained_low=0.3,
        chained_high=0.7,
    )


def no_client():
    raise AssertionError("a detector must not open a client while it is built")


def test_the_obico_backend_builds_an_obico_detector():
    assert isinstance(build_detector(settings_for("obico"), no_client), ObicoDetector)


def test_the_vision_backend_builds_a_vision_detector():
    assert isinstance(build_detector(settings_for("vision"), no_client), VisionDetector)


def test_the_chained_backend_builds_the_chain():
    assert isinstance(build_detector(settings_for("chained"), no_client), ChainedDetector)


def test_the_vision_backend_does_not_need_an_obico_address():
    assert isinstance(build_detector(settings_for("vision", detector_url=""), no_client), VisionDetector)


def test_a_backend_without_what_it_needs_builds_nothing():
    assert build_detector(settings_for("vision", vision_api_key=""), no_client) is None
    assert build_detector(settings_for("unknown"), no_client) is None
