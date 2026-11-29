"""Confirm 01 on the web: a sensitive call answers 428 with the service's question and changes nothing;
posting the token to /api/confirmations runs it and returns what the call would have returned."""

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.presentation.web.api.app import create_app
from tests.integration.web.conftest import local_client

ITEMS = {"tasks": (TASK, {"title": "Gym"}), "events": (EVENT, {"title": "Gym"}),
         "reminders": (REMINDER, {"title": "Gym"}), "records": (RECORD, {"title": "Gym", "value": 1, "unit": "km"})}


@pytest.fixture
def asking(confirming_service):
    return local_client(create_app(confirming_service))


def held(response) -> str:
    """The token of a held call, after checking the 428 shape every frontend relies on."""
    assert response.status_code == 428
    body = response.json()
    assert body["detail"] == body["confirmation"]["question"]
    return body["confirmation"]["token"]


@pytest.mark.parametrize("path", ITEMS)
def test_a_delete_waits_for_the_users_yes(asking, confirming_service, path):
    kind, fields = ITEMS[path]
    item = confirming_service.create(kind, **fields)
    token = held(asking.delete(f"/api/{path}/{item.id}"))
    assert confirming_service.get(kind, item.id).title == "Gym"

    response = asking.post("/api/confirmations", json={"token": token})
    assert response.status_code == 200
    assert response.json()["kind"] == kind.label and response.json()["id"] == item.id
    with pytest.raises(NotFoundError):
        confirming_service.get(kind, item.id)


def test_a_token_works_once(asking, confirming_service):
    task = confirming_service.create(TASK, title="Gym")
    token = held(asking.delete(f"/api/tasks/{task.id}"))
    assert asking.post("/api/confirmations", json={"token": token}).status_code == 200
    assert asking.post("/api/confirmations", json={"token": token}).status_code == 404


def test_an_unknown_token_is_not_found(asking):
    assert asking.post("/api/confirmations", json={"token": "made-up"}).status_code == 404


def test_a_series_wide_edit_returns_the_updated_item(asking, confirming_service, clock):
    task = confirming_service.create(TASK, title="Gym", target_date=clock.now().date(),
                                     recurrence=RecurrenceRule("weekly"))
    token = held(asking.patch(f"/api/tasks/{task.id}", json={"title": "Swim"}))
    body = asking.post("/api/confirmations", json={"token": token}).json()
    assert body["title"] == "Swim" and "days_to_start" in body


def test_a_tag_merge_returns_the_rename_count(asking, confirming_service):
    confirming_service.create(TASK, title="a", tags=["home"])
    confirming_service.create(TASK, title="b", tags=["house"])
    token = held(asking.patch("/api/tags/home", json={"new_name": "house"}))
    assert asking.post("/api/confirmations", json={"token": token}).json() == {"renamed": 1}


def test_calls_that_need_no_yes_run_at_once(asking, confirming_service):
    task = confirming_service.create(TASK, title="Gym")
    assert asking.patch(f"/api/tasks/{task.id}", json={"title": "Swim"}).json()["title"] == "Swim"
