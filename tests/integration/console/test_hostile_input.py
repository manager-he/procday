"""Hostile or extreme input typed into the console, and hostile text stored by another front end that the
console then shows. The console must report an error and carry on, and must never pass terminal control
sequences through to the screen."""

from datetime import date

import pytest

from procday.domain.item import TITLE_MAX_LENGTH
from procday.domain.kinds import EVENT, REMINDER, TASK
from tests.known_issues import known_issue

ESCAPES = ["\x1b[2J\x1b[H", "\x1b]0;pwned\x07", "\x1b[31mred\x1b[0m", "\r\x1b[KError: fake", "\x07\x08\x7f"]


def crash_free(run_app, service, values):
    """Run the console; an exception that escapes it is the failure being tested, not a test error."""
    try:
        return run_app(service, values)
    except (OverflowError, KeyboardInterrupt) as error:
        pytest.fail(f"the console crashed: {type(error).__name__}: {error}")


@pytest.mark.parametrize("payload", ["'; DROP TABLE item; --", "<script>alert(1)</script>", "{0}%s"])
def test_hostile_text_is_stored_and_shown_as_typed(app_service, run_app, payload):
    output = run_app(app_service, ["3", "2", payload, "", "", "", "1", "n", "", "b", "q"])
    assert any(payload in line for line in output if line.startswith("1 "))
    assert app_service.list(REMINDER)[0].title == payload


@known_issue("Control characters in text reach the terminal")
@pytest.mark.parametrize("escape", ESCAPES)
def test_control_characters_in_stored_text_are_not_sent_to_the_terminal(app_service, run_app, escape):
    app_service.create(REMINDER, title=f"before{escape}after", tags=[f"t{escape}"[:30]])
    output = run_app(app_service, ["3", "1", "n", "", "b", "q"])
    shown = "\n".join(output)
    assert "before" in shown and not any(char in shown for char in "\x1b\x07\x08\x7f\r")


@pytest.mark.parametrize("section, action", [("1", "4"), ("1", "5"), ("2", "4"), ("3", "4"), ("4", "4")])
def test_an_id_too_large_to_store_is_an_error_not_a_crash(app_service, run_app, section, action):
    output = crash_free(run_app, app_service, [section, action, "99999999999999999999", "b", "q"])
    assert any(line.startswith("Error:") for line in output) and output[-1] == "Goodbye."


def test_a_priority_too_large_to_store_is_an_error_not_a_crash(app_service, run_app):
    output = crash_free(run_app, app_service, ["1", "3", "Huge", "", "", "", "9" * 30, "", "n", "b", "q"])
    assert any(line.startswith("Error:") for line in output)


def test_a_summary_for_the_last_week_of_the_calendar_is_not_a_crash(app_service, run_app):
    output = crash_free(run_app, app_service, ["5", "1", "9999-12-31", "b", "q"])
    assert output[-1] == "Goodbye."


def test_a_title_up_to_the_limit_is_kept_and_a_longer_one_is_an_error(app_service, run_app):
    output = run_app(app_service, ["3", "2", "x" * 50_000, "", "", "", "3", "2", "x" * TITLE_MAX_LENGTH, "", "", "", "b", "q"])
    assert f"Error: title must be at most {TITLE_MAX_LENGTH} characters" in output
    assert [reminder.title for reminder in app_service.list(REMINDER)] == ["x" * TITLE_MAX_LENGTH]


def test_an_item_of_another_kind_cannot_be_edited_through_its_id(app_service, run_app):
    event = app_service.create(EVENT, title="Concert", begin_date=date(2026, 3, 2))
    output = run_app(app_service, ["1", "5", str(event.id), "b", "q"])
    assert f"Error: task {event.id} not found" in output
    assert app_service.get(EVENT, event.id).status == "todo"


def test_a_long_tag_is_an_error_and_nothing_is_stored(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Tagged", "", "", "", "", "t" * 31, "n", "b", "q"])
    assert any("tag must be at most 30 characters" in line for line in output)
    assert app_service.list(TASK, include_undated=True) == []
