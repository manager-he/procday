"""End-to-end console flows on the real service, sample data, and a file database reopened by a new service."""

from datetime import date

from procday.dev_data import build_sample_data
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service
from procday.service.topics import WEEKLY_SUMMARY


def test_task_add_and_complete_flow(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Write docs", "", "", "", "", "", "n", "b", "q"])
    assert any("Created task 1: Write docs" in line for line in output)
    assert app_service.list(TASK, days=7, include_undated=True)[0].title == "Write docs"
    output = run_app(app_service, ["1", "5", "1", "b", "q"])
    assert any("Completed task 1" in line for line in output)


def test_record_flow_and_summary_use_service(app_service, run_app):
    month = date.today().strftime("%Y-%m")
    output = run_app(app_service, ["4", "1", "Lunch", "12.50", "USD", "", "", "Food", "b", "5", "2", month, "b", "q"])
    assert any("Created record 1: Lunch" in line for line in output)
    assert any("Total USD: 12.50" in line for line in output)


def test_event_add_and_status_flow(app_service, run_app):
    today = date.today().isoformat()
    output = run_app(app_service, ["2", "3", "Planning", "", today, "09:00", "", "", "", "", "n", "b", "q"])
    assert any("Created event 1: Planning" in line for line in output)
    assert app_service.list(EVENT, match="spanning")[0].title == "Planning"

    output = run_app(app_service, ["2", "5", "1", "completed", "b", "q"])
    assert any("Updated event 1 to completed" in line for line in output)


def test_reminder_add_finish_and_reopen_flow(app_service, run_app):
    output = run_app(app_service, ["3", "2", "Call the dentist", "", "", "Home", "b", "q"])
    assert any("Created reminder 1: Call the dentist" in line for line in output)
    assert app_service.list(REMINDER)[0].tags == ["home"]

    output = run_app(app_service, ["3", "4", "1", "b", "q"])
    assert any("Finished reminder 1" in line for line in output)
    assert app_service.list(REMINDER) == []

    output = run_app(app_service, ["3", "5", "1", "b", "q"])
    assert any("Reopened reminder 1" in line for line in output)
    assert app_service.list(REMINDER)[0].status == "todo"


def test_dev_data_exercises_all_domain_areas(app_service):
    build_sample_data(app_service, date.today())
    assert app_service.list(TASK, days=7, include_undated=True)
    assert app_service.list(EVENT, match="spanning")
    assert app_service.list(REMINDER)
    assert app_service.list(RECORD, start=date.today().replace(day=1), end=date.today())
    assert app_service.report(WEEKLY_SUMMARY, reference_date=date.today())


def test_file_database_persists_across_service_instances(tmp_path):
    database = tmp_path / "procday.db"
    factory = PersistenceFactory()
    factory.config_db(f"sqlite:///{database}")
    first = Service(factory)
    first.set_up_user("Persistent")
    first.create(TASK, title="Survives restart")

    reopened_factory = PersistenceFactory()
    reopened_factory.config_db(f"sqlite:///{database}")
    reopened = Service(reopened_factory)
    assert reopened.user().name == "Persistent"
    assert [task.title for task in reopened.list(TASK, days=7, include_undated=True)] == ["Survives restart"]
