from datetime import date

from procday.domain.kinds import REMINDER


def test_reminder_list_filters_by_tag_and_finished_state(app_service, run_app):
    app_service.create(REMINDER, title="Home task", tags=["home"])
    app_service.create(REMINDER, title="Work task", tags=["work"])
    finished = app_service.create(REMINDER, title="Finished home task", tags=["home"])
    app_service.update(REMINDER, finished.id, status="completed")

    active = run_app(app_service, ["3", "1", "n", "home", "b", "q"])
    assert any("Home task" in line for line in active)
    assert not any("Work task" in line or "Finished home task" in line for line in active)

    including_finished = run_app(app_service, ["3", "1", "y", "home", "b", "q"])
    assert any("Finished home task" in line for line in including_finished)


def test_reminder_edit_keeps_values_and_dash_clears_tags(app_service, run_app):
    item = app_service.create(REMINDER, title="Call", description="Dentist", begin_date=date.today(), tags=["health"])
    output = run_app(app_service, ["3", "3", str(item.id), "", "", "", "", "-", "b", "q"])

    updated = app_service.get(REMINDER, item.id)
    assert any(f"Updated reminder {item.id}." in line for line in output)
    assert updated.title == "Call"
    assert updated.description == "Dentist"
    assert updated.tags == []


def test_reminder_delete_requires_confirmation(app_service, run_app):
    declined = app_service.create(REMINDER, title="Keep me")
    confirmed = app_service.create(REMINDER, title="Remove me")
    output = run_app(app_service, ["3", "6", str(declined.id), "n", "b", "3", "6", str(confirmed.id), "y", "b", "q"])

    assert app_service.get(REMINDER, declined.id).title == "Keep me"
    assert any(f"Deleted reminder {confirmed.id}." in line for line in output)
    assert app_service.list(REMINDER) == [app_service.get(REMINDER, declined.id)]


def test_reminder_date_and_time_round_trip(app_service, run_app):
    day = date.today().isoformat()
    output = run_app(app_service, ["3", "2", "Appointment", "Bring papers", day, "14:30", "calendar", "b", "q"])

    item = app_service.get(REMINDER, 1)
    assert any("Created reminder 1: Appointment" in line for line in output)
    assert item.begin_date == date.today()
    assert item.begin_time.strftime("%H:%M") == "14:30"
