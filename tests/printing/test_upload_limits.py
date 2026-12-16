import pytest
from pydantic import ValidationError

from app.printing.domain.upload_limits import UploadLimits
from tests.settings_fakes import isolated_settings

MEGABYTE = 1024 * 1024


def test_by_default_there_is_no_total_limit_and_a_part_is_fifty_megabytes() -> None:
    settings = isolated_settings()
    assert (settings.max_upload_megabytes, settings.upload_chunk_megabytes) == (0, 50)


@pytest.mark.parametrize("value", [0, 1, 50, 90])
def test_a_part_size_from_one_to_ninety_megabytes_is_accepted(value: int) -> None:
    assert isolated_settings(upload_chunk_megabytes=value or 1).upload_chunk_megabytes == (value or 1)


@pytest.mark.parametrize("value", [0, -1, 91])
def test_a_part_size_outside_one_to_ninety_megabytes_is_refused(value: int) -> None:
    with pytest.raises(ValidationError):
        isolated_settings(upload_chunk_megabytes=value)


def test_a_negative_total_limit_is_refused() -> None:
    with pytest.raises(ValidationError):
        isolated_settings(max_upload_megabytes=-1)


def test_the_limits_are_worked_out_in_bytes_from_the_settings() -> None:
    limits = UploadLimits.from_settings(isolated_settings(max_upload_megabytes=300, upload_chunk_megabytes=40))
    assert limits.total_bytes == 300 * MEGABYTE
    assert limits.chunk_bytes == 40 * MEGABYTE
    assert limits.max_chunk_bytes > limits.chunk_bytes


def test_no_total_limit_is_zero_bytes() -> None:
    assert UploadLimits.from_settings(isolated_settings()).total_bytes == 0


def test_the_number_of_parts_is_bounded_by_a_sanity_value_that_follows_the_part_size() -> None:
    small = UploadLimits.from_settings(isolated_settings(upload_chunk_megabytes=10))
    large = UploadLimits.from_settings(isolated_settings(upload_chunk_megabytes=50))
    assert small.max_chunks > large.max_chunks > 50
    assert large.max_chunks * large.chunk_bytes >= 100 * 1024 * MEGABYTE


def test_a_total_limit_above_the_sanity_value_raises_the_number_of_parts() -> None:
    plain = UploadLimits.from_settings(isolated_settings())
    huge = UploadLimits.from_settings(isolated_settings(max_upload_megabytes=1024 * 1024))
    assert huge.max_chunks > plain.max_chunks
