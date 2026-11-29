from datetime import date, timedelta

from procday.domain.kinds import EVENT


def test_event_edit_and_status_validation(app_service, run_app):
    item = app_service.create(EVENT, title="Planning", description="Team", begin_date=date.today(), location="Office", link="https://example.test", tags=["work"])
    output = run_app(app_service, ["2", "4", str(item.id), "", "", "Updated planning", "", "", "Home", "-", "", "b",
                                   "2", "5", str(item.id), "unknown", "missed", "b", "q"])

    updated = app_service.get(EVENT, item.id)
    assert updated.title == "Updated planning"
    assert updated.location == "Home"
    assert updated.link is None
    assert updated.status == "missed"
    assert any("Choose one of: todo, in progress, completed, missed." in line for line in output)


def test_today_includes_event_spanning_the_day(app_service, run_app):
    today = date.today()
    event = app_service.create(EVENT, title="Conference", begin_date=today - timedelta(days=1), end_date=today + timedelta(days=1))

    output = run_app(app_service, ["2", "1", "b", "q"])

    assert any(f"{event.id}" in line and "Conference" in line for line in output)


def test_recurring_event_appears_in_agenda_range(app_service, run_app):
    today = date.today()
    end = today + timedelta(days=14)
    output = run_app(app_service, ["2", "3", "Team sync", "", today.isoformat(), "09:00", "", "", "", "", "y",
                                   "weekly", "1", end.isoformat(), "b", "2", "2", today.isoformat(), end.isoformat(),
                                   "b", "q"])

    occurrence_dates = {(today + timedelta(days=offset)).isoformat() for offset in (0, 7, 14)}
    occurrences = [line for line in output if "Team sync" in line and any(day in line for day in occurrence_dates)]
    assert len(occurrences) == 3
