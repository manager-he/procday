from datetime import date, timedelta


from procday.bootstrap import build_service
from procday.presentation.web.api.app import create_app
from tests.integration.web.conftest import local_client

TODAY = date.today().isoformat()


def test_first_launch_sets_up_the_user_once(new_client):
    assert new_client.get("/api/user").status_code == 404
    assert new_client.get("/api/tasks").status_code == 404
    created = new_client.post("/api/user", json={"name": "Ada"})
    assert created.status_code == 201
    assert created.json()["name"] == "Ada"
    assert new_client.get("/api/user").json()["id"] == created.json()["id"]
    assert new_client.post("/api/user", json={"name": "Again"}).status_code == 409


def test_task_lifecycle(client):
    created = client.post("/api/tasks", json={"title": " Write report ", "target_date": TODAY,
                                              "target_time": "09:30", "tags": ["Work"], "priority": 2})
    assert created.status_code == 201
    task = created.json()
    assert task["kind"] == "task" and task["title"] == "Write report" and task["tags"] == ["work"]
    assert task["target_time"] == "09:30:00" and task["status"] == "todo"
    assert "user_id" not in task

    assert [t["id"] for t in client.get("/api/tasks").json()] == [task["id"]]
    assert client.get(f"/api/tasks/{task['id']}").json() == task

    renamed = client.patch(f"/api/tasks/{task['id']}", json={"title": "Final report"}).json()
    assert renamed["target_date"] == TODAY and renamed["priority"] == 2  # left out: unchanged
    cleared = client.patch(f"/api/tasks/{task['id']}", json={"target_time": None}).json()
    assert cleared["target_time"] is None and cleared["target_date"] == TODAY  # null: cleared
    done = client.patch(f"/api/tasks/{task['id']}", json={"status": "completed"}).json()
    assert done["status"] == "completed" and done["completed_at"] is not None

    assert client.delete(f"/api/tasks/{task['id']}").status_code == 200
    missing = client.get(f"/api/tasks/{task['id']}")
    assert missing.status_code == 404 and isinstance(missing.json()["detail"], str)


def test_invalid_input_is_422(client):
    assert client.post("/api/tasks", json={"title": "   "}).status_code == 422  # service rule
    assert client.post("/api/tasks", json={"title": "x", "colour": "red"}).status_code == 422  # unknown field
    assert client.post("/api/tasks", json={"title": "x", "target_date": "soon"}).status_code == 422
    task = client.post("/api/tasks", json={"title": "x"}).json()
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "missed"}).status_code == 422
    assert client.get("/api/tasks", params={"start": TODAY, "end": "2000-01-01"}).status_code == 422


def test_recurring_task_occurrences(client):
    client.post("/api/tasks", json={"title": "Practice", "target_date": TODAY,
                                    "recurrence": {"frequency": "daily", "max_occurrences": 3}})
    tasks = client.get("/api/tasks", params={"days": 6}).json()
    assert len(tasks) == 3 and len({t["recurrence_id"] for t in tasks}) == 1


def test_events_and_agenda(client):
    event = client.post("/api/events", json={"title": "Sync", "begin_date": TODAY, "begin_time": "11:00",
                                              "location": "Room 1"}).json()
    client.post("/api/tasks", json={"title": "Prep", "target_date": TODAY})
    assert [e["id"] for e in client.get("/api/events").json()] == [event["id"]]
    assert client.patch(f"/api/events/{event['id']}", json={"status": "in progress"}).json()["status"] == "in progress"
    agenda = client.get("/api/reports/agenda", params={"start": TODAY, "end": TODAY}).json()
    assert sorted(entry["kind"] for entry in agenda) == ["event", "task"]


def test_reminders(client):
    reminder = client.post("/api/reminders", json={"title": "Call", "tags": ["home"]}).json()
    client.patch(f"/api/reminders/{reminder['id']}", json={"status": "completed"})
    assert client.get("/api/reminders").json() == []
    assert len(client.get("/api/reminders", params={"include_finished": True}).json()) == 1


def test_records_and_monthly_overview(client):
    record = client.post("/api/records", json={"title": "Coffee", "value": 4.5, "unit": "USD",
                                               "tags": ["food"]}).json()
    assert record["value"] == 4.5 and record["record_date"] == TODAY and record["kind"] == "record"
    listed = client.get("/api/records", params={"start": TODAY, "end": TODAY}).json()
    assert [r["id"] for r in listed] == [record["id"]]
    assert client.get("/api/records").status_code == 422  # start and end are required
    today = date.today()
    overview = client.get("/api/reports/monthly-overview", params={"year": today.year, "month": today.month}).json()
    assert overview["record_count"] == 1 and overview["totals_by_unit"] == {"USD": 4.5}
    assert overview["tag_totals"][0]["tag"] == "food"


def test_weekly_summary(client):
    task = client.post("/api/tasks", json={"title": "Done", "target_date": TODAY}).json()
    client.patch(f"/api/tasks/{task['id']}", json={"status": "completed"})
    summary = client.get("/api/reports/weekly-summary").json()
    assert summary["completed_count"] == 1 and summary["completed_tasks"][0]["id"] == task["id"]


def test_tags(client):
    client.post("/api/tasks", json={"title": "a", "tags": ["home"]})
    client.post("/api/reminders", json={"title": "b", "tags": ["home", "ideas"]})
    assert {t["name"]: t["count"] for t in client.get("/api/tags").json()} == {"home": 2, "ideas": 1}
    assert [t["name"] for t in client.get("/api/tags", params={"kind": "task"}).json()] == ["home"]
    assert client.patch("/api/tags/home", json={"new_name": "house"}).json() == {"renamed": 2}
    assert {t["name"] for t in client.get("/api/tags").json()} == {"house", "ideas"}


def test_dev_service_is_shared_across_request_threads():
    client = local_client(create_app(build_service(dev=True)))
    assert client.get("/api/user").json()["name"] == "Dev user"
    week = (date.today() + timedelta(days=6)).isoformat()
    assert client.get("/api/reports/agenda", params={"start": TODAY, "end": week}).json()


def test_built_frontend_is_served_when_present(service, tmp_path):
    (tmp_path / "index.html").write_text("<p>ProcDay</p>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    client = local_client(create_app(service, frontend_dir=tmp_path))
    assert "ProcDay" in client.get("/").text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/api/user").status_code == 200
    assert local_client(create_app(service, frontend_dir=tmp_path / "missing")).get("/").status_code == 404


def test_client_side_routes_get_index_but_missing_files_and_api_do_not(service, tmp_path):
    (tmp_path / "index.html").write_text("<p>ProcDay</p>")
    client = local_client(create_app(service, frontend_dir=tmp_path))
    assert "ProcDay" in client.get("/tasks/3").text
    assert client.get("/assets/missing.js").status_code == 404
    assert client.get("/api/nothing").status_code == 404
    assert client.get("/api").status_code == 404


def test_items_carry_day_counts_and_progress(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    soon = (date.today() + timedelta(days=3)).isoformat()
    task = client.post("/api/tasks", json={"title": "t", "target_date": TODAY, "ddl_date": soon}).json()
    assert (task["days_to_start"], task["days_to_end"], task["overdue"], task["finished"]) == (0, 3, False, False)
    late = client.post("/api/reminders", json={"title": "r", "begin_date": yesterday}).json()
    assert late["days_to_start"] == -1 and late["overdue"] is True and "days_to_end" not in late
    event = client.post("/api/events", json={"title": "e", "begin_date": yesterday}).json()
    assert client.patch(f"/api/events/{event['id']}", json={"status": "missed"}).json()["finished"] is True
    record = client.post("/api/records", json={"title": "c", "value": 1, "unit": "USD"}).json()
    assert record["days_to_start"] == 0 and "overdue" not in record


def test_daily_agenda_and_units(client):
    end = (date.today() + timedelta(days=2)).isoformat()
    client.post("/api/events", json={"title": "Trip", "begin_date": TODAY, "end_date": end})
    days = client.get("/api/reports/daily-agenda", params={"start": TODAY, "end": end}).json()
    assert [len(d["entries"]) for d in days] == [1, 1, 1] and days[1]["entries"][0]["kind"] == "event"
    client.post("/api/records", json={"title": "c", "value": 1, "unit": "USD"})
    assert client.get("/api/units").json() == [{"name": "USD", "count": 1}]


def test_task_status_filter_and_orders(client):
    done = client.post("/api/tasks", json={"title": "done", "target_date": TODAY}).json()
    client.post("/api/tasks", json={"title": "open", "target_date": TODAY})
    client.patch(f"/api/tasks/{done['id']}", json={"status": "completed"})
    listed = client.get("/api/tasks", params={"status": "completed", "order": "completion"}).json()
    assert [t["title"] for t in listed] == ["done"]
    assert client.get("/api/tasks", params={"order": "newest"}).status_code == 422
    summary = client.get("/api/reports/weekly-summary").json()
    assert summary["completion_rate"] == 0.5


def test_today_comes_from_the_service(clocked_service):
    client = local_client(create_app(clocked_service))
    assert client.get("/api/today").json() == {"today": "2026-03-02"}


def test_pages_are_revalidated_so_switching_frontends_shows_the_new_one(service, tmp_path):
    (tmp_path / "index.html").write_text("<p>ProcDay</p>")
    (tmp_path / "app.js").write_text("console.log(1)")
    client = local_client(create_app(service, frontend_dir=tmp_path))
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/tasks/3").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/app.js").headers
