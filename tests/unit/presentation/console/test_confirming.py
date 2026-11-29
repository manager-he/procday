"""ConfirmingService: the console asks the service's question, runs the call on yes, and cancels on no."""

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.presentation.console.confirming import ConfirmingService
from procday.presentation.console.prompts import CancelFlow, Prompter
from procday.service.topics import TAGS


def confirming(service, *answers):
    asked, replies = [], iter(answers)
    prompter = Prompter(lambda prompt: asked.append(prompt) or next(replies), lambda text: None)
    return ConfirmingService(service, prompter), asked


def test_yes_runs_the_held_call(confirming_service):
    task = confirming_service.create(TASK, title="Gym")
    console, asked = confirming(confirming_service, "y")
    assert console.delete(TASK, task.id).id == task.id
    assert asked == [f"Delete task {task.id} 'Gym'? (y, n) [n]: "]
    with pytest.raises(NotFoundError):
        confirming_service.get(TASK, task.id)


@pytest.mark.parametrize("answer", ["n", "", ":cancel", " :CANCEL "])
def test_anything_but_yes_cancels_and_changes_nothing(confirming_service, answer):
    task = confirming_service.create(TASK, title="Gym")
    console, _ = confirming(confirming_service, answer)
    with pytest.raises(CancelFlow):
        console.delete(TASK, task.id)
    assert confirming_service.get(TASK, task.id).title == "Gym"


def test_an_unclear_answer_is_asked_again(confirming_service):
    task = confirming_service.create(TASK, title="Gym")
    console, asked = confirming(confirming_service, "yes please", "Y", "y")
    console.delete(TASK, task.id)
    assert len(asked) == 3


def test_calls_that_need_no_confirmation_pass_through_without_a_question(confirming_service):
    console, asked = confirming(confirming_service)
    task = console.create(TASK, title="Gym", tags=["fit"])
    assert console.get(TASK, task.id) == task
    assert console.update(TASK, task.id, title="Swim").title == "Swim"
    assert console.list(TASK, include_undated=True)[0].id == task.id
    assert console.report(TAGS) == [("fit", 1)]
    assert console.rename_tag("fit", "health") == 1
    assert (console.user().name, console.today()) == ("Tester", confirming_service.today())
    assert asked == []


def test_a_merge_of_tags_asks_first(confirming_service):
    confirming_service.create(TASK, title="a", tags=["snack"])
    confirming_service.create(TASK, title="b", tags=["food"])
    console, asked = confirming(confirming_service, "y")
    assert console.rename_tag("snack", "food") == 1
    assert "into existing tag 'food'" in asked[0]


def test_set_up_user_and_confirm_are_passed_through(factory):
    from procday.service.service import Service
    fresh = Service(factory, confirmations=True)
    console, _ = confirming(fresh)
    assert console.set_up_user("Ada").name == "Ada"
    with pytest.raises(NotFoundError):
        console.confirm("unknown")
