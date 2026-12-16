"""The rule of a project update: a null is ignored, an empty note clears the notes, no field is an error."""

import pytest

from app.projects.domain.changes import NoProjectChangesError, collect_project_changes


def test_only_the_given_fields_are_kept():
    assert collect_project_changes(name="Lamp", notes=None, notes_given=False) == {"name": "Lamp"}


def test_a_note_is_kept():
    assert collect_project_changes(name=None, notes="# Hello", notes_given=True) == {"notes": "# Hello"}


def test_an_empty_note_clears_the_notes():
    assert collect_project_changes(name=None, notes="", notes_given=True) == {"notes": None}


def test_a_null_note_that_was_sent_clears_the_notes():
    assert collect_project_changes(name=None, notes=None, notes_given=True) == {"notes": None}


def test_a_null_note_that_was_not_sent_changes_nothing_and_is_an_error():
    with pytest.raises(NoProjectChangesError):
        collect_project_changes(name=None, notes=None, notes_given=False)
