"""The rules of the files of a project: what is added by name, what is stored, and the names of stored files."""

import pytest

from app.projects.domain.errors import CoverImageTypeError, GcodeStaysOnPrinterError, NotAGcodeFileError
from app.projects.domain.files import (
    cover_file_name,
    cover_pattern,
    cover_url,
    file_type_of,
    is_stored_on_disk,
    require_cover_image,
    require_gcode_by_name,
    require_importable,
    stored_upload_name,
)


def test_the_type_of_a_file_is_its_lowercase_extension():
    assert file_type_of("Part.STL") == "stl"
    assert file_type_of("dir/box.3mf") == "3mf"


def test_a_file_without_an_extension_has_the_type_file():
    assert file_type_of("README") == "file"
    assert file_type_of("") == "file"


def test_only_a_gcode_file_is_added_by_name():
    require_gcode_by_name("gcode")
    with pytest.raises(NotAGcodeFileError):
        require_gcode_by_name("stl")


def test_a_gcode_file_cannot_be_imported():
    require_importable("stl")
    with pytest.raises(GcodeStaysOnPrinterError):
        require_importable("gcode")


def test_only_a_file_that_is_not_gcode_is_stored_on_disk():
    assert is_stored_on_disk("stl") is True
    assert is_stored_on_disk("gcode") is False


def test_a_stored_upload_keeps_the_last_part_of_the_original_name_behind_a_token():
    assert stored_upload_name("a1b2c3d4", "C:\\models\\box.stl") == "a1b2c3d4_box.stl"
    assert stored_upload_name("a1b2c3d4", "../up/box.stl") == "a1b2c3d4_box.stl"


def test_a_stored_upload_without_a_name_is_called_file():
    assert stored_upload_name("a1b2c3d4", None) == "a1b2c3d4_file"
    assert stored_upload_name("a1b2c3d4", "dir/") == "a1b2c3d4_file"


def test_a_cover_must_be_a_known_image_type():
    for name in ("a.png", "a.JPG", "a.jpeg", "a.webp", "a.gif"):
        require_cover_image(name)
    with pytest.raises(CoverImageTypeError):
        require_cover_image("a.bmp")


def test_the_names_of_a_stored_cover():
    assert cover_pattern(7) == "cover_7_*"
    assert cover_file_name(7, "0a1b2c3d", ".png") == "cover_7_0a1b2c3d.png"
    assert cover_url(7, "0a1b2c3d") == "/api/projects/7/cover?v=0a1b2c3d"
