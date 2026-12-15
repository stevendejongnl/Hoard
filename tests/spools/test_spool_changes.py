"""The rule of a spool update: only the given fields change, an empty tag clears the tag, no field is an error."""

import pytest

from app.spools.domain.changes import NoSpoolChangesError, collect_spool_changes


def test_only_the_given_fields_are_kept():
    assert collect_spool_changes({"notes": "dry", "brand": None, "active": False}) == {"notes": "dry", "active": False}


def test_an_empty_tag_clears_the_tag():
    assert collect_spool_changes({"tag_id": "", "notes": None}) == {"tag_id": None}


def test_a_tag_is_kept():
    assert collect_spool_changes({"tag_id": "04:a2"}) == {"tag_id": "04:a2"}


def test_no_given_field_is_an_error():
    with pytest.raises(NoSpoolChangesError):
        collect_spool_changes({"notes": None, "brand": None})
