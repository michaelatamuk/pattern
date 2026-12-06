import pytest

from pattern.application import progress
from pattern.domain.errors import Validation


def test_note_is_separate_from_mastery(ctx):
    card = progress.set_note(
        ctx,
        "two-pointers",
        {"user_confidence": 2, "user_override_level": "learning", "note": "shaky on duplicates"},
    )
    assert card["level"] == "untested"  # projection is unchanged
    assert card["user_confidence"] == 2
    assert card["user_override_level"] == "learning"
    assert card["note"] == "shaky on duplicates"
    again = progress.pattern_mastery(ctx, "two-pointers")
    assert again["user_override_level"] == "learning"


def test_note_validation(ctx):
    with pytest.raises(Validation):
        progress.set_note(ctx, "two-pointers", {"user_confidence": 9})
    with pytest.raises(Validation):
        progress.set_note(ctx, "two-pointers", {"user_override_level": "wizard"})


def test_note_over_http(api_client, client_headers):
    saved = api_client.put(
        "/api/patterns/sliding-window/note",
        headers=client_headers,
        json={"user_confidence": 4, "user_override_level": "practiced", "note": "window still fuzzy"},
    ).json()
    assert saved["user_confidence"] == 4
    assert saved["user_override_level"] == "practiced"
    bad = api_client.put(
        "/api/patterns/sliding-window/note",
        headers=client_headers,
        json={"user_override_level": "wizard"},
    )
    assert bad.status_code == 400
