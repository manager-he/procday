"""Every way a client can send a bad request: wrong types, unknown names, impossible values, and
windows out of range, for every endpoint. Each is a 4xx with a reason, and nothing is stored."""

from urllib.parse import quote

import pytest
from sqlalchemy import text

from tests.known_issues import known_issue

DAY = "2026-03-02"


def stored_rows(factory):
    """Items of every kind, cancelled ones too, and recurrence rules."""
    with factory.engine.connect() as connection:
        return sum(connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() for table in ("item", "recurrence"))


@pytest.mark.parametrize("path, body", [
    ("/api/tasks", {}),
    ("/api/tasks", {"title": ""}),
    ("/api/tasks", {"title": None}),
    ("/api/tasks", {"title": 5}),
    ("/api/tasks", {"title": ["x"]}),
    ("/api/tasks", {"title": "t", "priority": 0}),
    ("/api/tasks", {"title": "t", "priority": "high"}),
    ("/api/tasks", {"title": "t", "priority": None}),
    ("/api/tasks", {"title": "t", "target_time": "09:00"}),
    ("/api/tasks", {"title": "t", "target_date": "2026-02-30"}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "target_time": "25:00"}),
    ("/api/tasks", {"title": "t", "target_date": "2026-03-03", "ddl_date": DAY}),
    ("/api/tasks", {"title": "t", "tags": "work"}),
    ("/api/tasks", {"title": "t", "tags": ["x" * 31]}),
    ("/api/tasks", {"title": "t", "recurrence": {"frequency": "daily"}}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "recurrence": {"frequency": "hourly"}}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "recurrence": {"frequency": "daily", "interval": 0}}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "recurrence": {"frequency": "daily", "max_occurrences": 0}}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "recurrence": {"frequency": "daily", "end_date": "2026-03-01"}}),
    ("/api/tasks", {"title": "t", "target_date": DAY, "recurrence": {"frequency": "daily", "colour": 1}}),
    ("/api/tasks", {"title": "t", "status": "completed"}),
    ("/api/events", {"title": "e", "begin_date": DAY, "end_date": "2026-03-01"}),
    ("/api/events", {"title": "e", "end_time": "10:00"}),
    ("/api/reminders", {"title": "r", "begin_time": "10:00"}),
    ("/api/records", {"title": "r", "value": "1"}),
    ("/api/records", {"title": "r", "value": "abc", "unit": "USD"}),
    ("/api/records", {"title": "r", "value": "NaN", "unit": "USD"}),
    ("/api/records", {"title": "r", "value": "Infinity", "unit": "USD"}),
    ("/api/records", {"title": "r", "value": "1", "unit": "  "}),
    ("/api/records", {"title": "r", "value": "1", "unit": "USD", "record_class": 5}),
])
def test_bad_creates_are_422_and_store_nothing(client, factory, path, body):
    response = client.post(path, json=body)
    assert response.status_code == 422, response.text
    assert stored_rows(factory) == 0


@pytest.mark.parametrize("path, create, change", [
    ("tasks", {"title": "t"}, {"status": "missed"}),
    ("tasks", {"title": "t"}, {"status": "cancelled"}),
    ("tasks", {"title": "t"}, {"title": None}),
    ("tasks", {"title": "t"}, {"title": "  "}),
    ("tasks", {"title": "t"}, {"priority": None}),
    ("events", {"title": "e"}, {"status": "done"}),
    ("reminders", {"title": "r"}, {"status": "in progress"}),
    ("records", {"title": "r", "value": "1", "unit": "USD"}, {"value": None}),
    ("records", {"title": "r", "value": "1", "unit": "USD"}, {"unit": None}),
    ("records", {"title": "r", "value": "1", "unit": "USD"}, {"record_date": None}),
])
def test_bad_updates_are_422_and_change_nothing(client, path, create, change):
    item = client.post(f"/api/{path}", json=create).json()
    assert client.patch(f"/api/{path}/{item['id']}", json=change).status_code == 422
    assert client.get(f"/api/{path}/{item['id']}").json() == item


@pytest.mark.parametrize("path", ["/api/tasks/abc", "/api/tasks/1.5", "/api/tasks/0", "/api/tasks/-3"])
def test_bad_ids_are_422(client, path):
    assert client.get(path).status_code == 422


@pytest.mark.parametrize("path, params", [
    ("/api/tasks", {"start": DAY, "end": "2026-03-01"}),
    ("/api/tasks", {"start": "2026-01-01", "end": "2027-01-02"}),
    ("/api/tasks", {"days": -1}),
    ("/api/tasks", {"days": 366}),
    ("/api/tasks", {"days": 7, "start": DAY}),
    ("/api/tasks", {"by": "title"}),
    ("/api/tasks", {"order": "random"}),
    ("/api/tasks", {"status": "missed"}),
    ("/api/tasks", {"include_undated": "maybe"}),
    ("/api/events", {"match": "inside"}),
    ("/api/events", {"start": "yesterday"}),
    ("/api/records", {}),
    ("/api/records", {"start": DAY}),
    ("/api/records", {"start": DAY, "end": DAY, "order": "oldest"}),
    ("/api/reports/agenda", {"start": DAY}),
    ("/api/reports/agenda", {"start": "2026-01-01", "end": "2027-01-02"}),
    ("/api/reports/daily-agenda", {"start": DAY, "end": "2026-03-01"}),
    ("/api/reports/weekly-summary", {"reference_date": "2026-3-2x"}),
    ("/api/reports/monthly-overview", {"year": 2026}),
    ("/api/reports/monthly-overview", {"year": 2026, "month": 13}),
    ("/api/reports/monthly-overview", {"year": 0, "month": 1}),
    ("/api/reports/monthly-overview", {"year": "MMXXVI", "month": 1}),
    ("/api/tags", {"kind": "note"}),
])
def test_bad_queries_are_422(client, path, params):
    assert client.get(path, params=params).status_code == 422


@pytest.mark.parametrize("body", [{}, {"new_name": ""}, {"new_name": None}, {"new_name": "x" * 31},
                                  {"new_name": "a", "extra": 1}])
def test_bad_tag_renames_are_422(client, body):
    client.post("/api/tasks", json={"title": "t", "tags": ["home"]})
    assert client.patch("/api/tags/home", json=body).status_code == 422
    assert client.get("/api/tags").json() == [{"name": "home", "count": 1}]


def test_unknown_items_are_404_for_every_action(client):
    for path in ("tasks", "events", "reminders", "records"):
        assert client.get(f"/api/{path}/999").status_code == 404
        assert client.patch(f"/api/{path}/999", json={"title": "x"}).status_code == 404
        assert client.delete(f"/api/{path}/999").status_code == 404


def test_an_item_of_another_kind_is_404(client):
    event = client.post("/api/events", json={"title": "e"}).json()
    assert client.get(f"/api/tasks/{event['id']}").status_code == 404
    assert client.delete(f"/api/reminders/{event['id']}").status_code == 404
    assert client.get(f"/api/events/{event['id']}").status_code == 200


def test_a_second_setup_is_409(client):
    assert client.post("/api/user", json={"name": "Again"}).status_code == 409


def test_setup_rejects_unknown_fields(new_client):
    assert new_client.post("/api/user", json={"name": "Ada", "id": 5}).status_code == 422
    assert new_client.get("/api/user").status_code == 404


def test_unicode_round_trips(client):
    title = "Café ☕ 漢字 🚀 ‮"
    task = client.post("/api/tasks", json={"title": title, "tags": ["Ünï"]}).json()
    assert client.get(f"/api/tasks/{task['id']}").json()["title"] == title
    assert task["tags"] == ["ünï"]


@pytest.mark.parametrize("tag", ["work home", "50%", "c++", "a?b", "#hash"])
def test_tags_with_url_special_characters_can_be_renamed(client, tag):
    client.post("/api/tasks", json={"title": "t", "tags": [tag]})
    response = client.patch(f"/api/tags/{quote(tag, safe='')}", json={"new_name": "renamed"})
    assert response.json() == {"renamed": 1}


@known_issue("Tags containing a slash cannot be renamed on the web")
def test_a_tag_with_a_slash_can_be_renamed(client):
    client.post("/api/tasks", json={"title": "t", "tags": ["work/home"]})
    response = client.patch(f"/api/tags/{quote('work/home', safe='')}", json={"new_name": "work"})
    assert response.status_code == 200 and response.json() == {"renamed": 1}
