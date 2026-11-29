"""Keyboard interaction in the console: Ctrl+D and Ctrl+C at every level, `:cancel`, `b`, `-`, defaults,
and input that is not what a prompt expects. Whatever the user presses, the app either goes on or says
goodbye, and a half-finished action stores nothing."""

from datetime import date

import pytest

from procday.domain.kinds import REMINDER, TASK
from procday.persistence.factory import PersistenceFactory
from procday.service.assistant.agent import Assistant
from procday.service.assistant.catalog import ToolCatalog
from procday.service.service import Service
from tests.fakes import ScriptedModel, say
from tests.integration.console.conftest import CTRL_C, CTRL_D

SECTIONS = ["1", "2", "3", "4", "5"]
DAY = date(2026, 3, 2)


def all_tasks(service):
    return service.list(TASK, include_undated=True)


# Ctrl+D (end of input).

def test_ctrl_d_at_the_main_menu_says_goodbye(app_service, run_app):
    assert run_app(app_service, [CTRL_D])[-1] == "Goodbye."


@pytest.mark.parametrize("section", SECTIONS)
def test_ctrl_d_in_a_section_menu_says_goodbye(app_service, run_app, section):
    assert run_app(app_service, [section, CTRL_D])[-1] == "Goodbye."


def test_ctrl_d_halfway_through_adding_a_task_stores_nothing(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Half typed", "", CTRL_D])
    assert output[-1] == "Goodbye."
    assert all_tasks(app_service) == []


def test_ctrl_d_at_a_confirmation_question_deletes_nothing(app_service, run_app):
    reminder = app_service.create(REMINDER, title="Keep me")
    output = run_app(app_service, ["3", "6", str(reminder.id), CTRL_D])
    assert output[-1] == "Goodbye."
    assert app_service.get(REMINDER, reminder.id).title == "Keep me"


def test_ctrl_d_at_first_launch_creates_no_user(run_app):
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory)
    assert run_app(service, [CTRL_D])[-1] == "Goodbye."
    assert service.user() is None


def test_ctrl_d_in_ask_ends_the_conversation(app_service, run_app):
    assistant = Assistant(ToolCatalog(app_service), ScriptedModel(say("Hi!")))
    output = run_app(app_service, ["a", "hello", CTRL_D], assistant=assistant)
    assert "Assistant: Hi!" in output and output[-1] == "Goodbye."
    assert assistant._conversations == {}


# Ctrl+C (interrupt). pytest stops the whole run on a KeyboardInterrupt, so it is turned into a failure.

def interrupted(run_app, service, values):
    try:
        return run_app(service, values)
    except KeyboardInterrupt:
        pytest.fail("Ctrl+C escaped the console as KeyboardInterrupt")


def test_ctrl_c_at_the_main_menu_says_goodbye(app_service, run_app):
    assert interrupted(run_app, app_service, [CTRL_C])[-1] == "Goodbye."


def test_ctrl_c_in_a_flow_cancels_it_and_stores_nothing(app_service, run_app):
    output = interrupted(run_app, app_service, ["1", "3", "Half typed", CTRL_C, "b", "q"])
    assert "Cancelled." in output and output[-1] == "Goodbye."
    assert all_tasks(app_service) == []


# :cancel, b, and q.

@pytest.mark.parametrize("cancel", [":cancel", ":CANCEL", "  :Cancel  "])
def test_cancel_in_any_spelling_abandons_the_action(app_service, run_app, cancel):
    output = run_app(app_service, ["1", "3", "Half typed", cancel, "b", "q"])
    assert "Cancelled." in output
    assert all_tasks(app_service) == []


@pytest.mark.parametrize("section", SECTIONS)
def test_cancel_in_a_section_menu_returns_to_the_main_menu(app_service, run_app, section):
    output = run_app(app_service, [section, ":cancel", "q"])
    assert output[-1] == "Goodbye."


@pytest.mark.parametrize("section", SECTIONS)
def test_b_backs_out_of_every_section(app_service, run_app, section):
    assert run_app(app_service, [section, "b", "q"])[-1] == "Goodbye."


def test_q_is_not_a_choice_inside_a_section(app_service, run_app):
    output = run_app(app_service, ["1", "q", "b", "q"])
    assert any(line.startswith("Choose one of: 1, 2, 3, 4, 5, 6, b") for line in output)


def test_b_in_ask_goes_back_to_the_menu(app_service, run_app):
    assistant = Assistant(ToolCatalog(app_service), ScriptedModel())
    assert run_app(app_service, ["a", "", "   ", "b", "q"], assistant=assistant)[-1] == "Goodbye."


# Input a prompt does not expect.

@pytest.mark.parametrize("typed", ["", "   ", "Q", "quit", "١", "x" * 100_000, "\x1b[A", "1;2", "\x00"])
def test_the_main_menu_takes_only_its_exact_choices(app_service, run_app, typed):
    output = run_app(app_service, [typed, "q"])
    assert output[-1] == "Goodbye."
    assert all(not line.startswith("\nTasks") for line in output)


def test_spaces_around_a_choice_are_ignored(app_service, run_app):
    output = run_app(app_service, [" 1 ", "b", "q"])
    assert "\nTasks" in output


@pytest.mark.parametrize("bad_id", ["abc", "1.5", "-1", "0", "", "  ", "1e3"])
def test_an_id_prompt_asks_again_until_it_gets_a_positive_whole_number(app_service, run_app, bad_id):
    task = app_service.create(TASK, title="Gym")
    output = run_app(app_service, ["1", "5", bad_id, str(task.id), "b", "q"])
    assert any("Enter a whole number of at least 1." in line for line in output)
    assert app_service.get(TASK, task.id).status == "completed"


@pytest.mark.parametrize("bad_date", ["tomorrow", "2026-02-30", "2026-13-01", "03/02/2026", "0000-01-01"])
def test_a_date_prompt_asks_again(app_service, run_app, bad_date):
    output = run_app(app_service, ["1", "3", "Dated", "", bad_date, "2026-03-02", "", "", "", "", "n", "b", "q"])
    assert any("Enter a date as YYYY-MM-DD." in line for line in output)
    assert [task.title for task in app_service.list(TASK, start=DAY, end=DAY)] == ["Dated"]


@pytest.mark.parametrize("bad_time", ["9am", "25:00", "12:60", "noon"])
def test_a_time_prompt_asks_again(app_service, run_app, bad_time):
    output = run_app(app_service, ["3", "2", "Timed", "", "2026-03-02", bad_time, "09:30", "", "b", "q"])
    assert any("Enter a time as HH:MM." in line for line in output)
    assert app_service.list(REMINDER)[0].begin_time.hour == 9


@pytest.mark.parametrize("bad_value", ["abc", "NaN", "Infinity", "-inf", "1,5", ""])
def test_a_number_prompt_asks_again(app_service, run_app, bad_value):
    output = run_app(app_service, ["4", "1", "Lunch", bad_value, "12.50", "USD", "", "", "", "b", "q"])
    assert any("Enter a finite number." in line for line in output)


def test_unicode_and_emoji_titles_round_trip(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Café ☕ 漢字", "", "", "", "", "", "n", "b", "q"])
    assert any("Created task 1: Café ☕ 漢字" in line for line in output)


def test_a_dash_clears_an_optional_field_but_not_a_required_one(app_service, run_app):
    task = app_service.create(TASK, title="Gym", description="notes")
    output = run_app(app_service, ["1", "4", str(task.id), "-", "-", "", "", "", "", "b", "q"])
    stored = app_service.get(TASK, task.id)
    assert stored.title == "-"  # A required field takes "-" as text.
    assert stored.description is None
    assert any("Updated task" in line for line in output)


def test_ctrl_c_in_ask_ends_the_conversation_and_goes_on(app_service, run_app):
    assistant = Assistant(ToolCatalog(app_service), ScriptedModel(say("Hi!")))
    output = run_app(app_service, ["a", "hello", CTRL_C, "q"], assistant=assistant)
    assert "Cancelled." in output and output[-1] == "Goodbye."
    assert assistant._conversations == {}
