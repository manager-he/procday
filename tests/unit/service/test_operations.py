"""Operation declarations: one typed definition per (topic, action), read by the director and the tools."""

from datetime import date

import pytest

from procday.domain.kinds import RECORD, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.assistant.catalog import ToolCatalog, read_arguments, tool_spec
from procday.service.operations import OPERATIONS, operation_for
from procday.service.operations.base import Operation
from procday.service.operations.reports import UnitCounts
from procday.service.service import Service
from procday.service.topics import AGENDA, TAGS, UNITS
from procday.service.vocabulary import Action


def test_every_operation_is_described():
    assert all(op.description and "\n\n" not in op.description for op in OPERATIONS)


def test_the_director_rules_come_from_the_fields():
    create = operation_for(RECORD, Action.CREATE)
    assert create.required == {"title", "value", "unit"}
    assert {"description", "record_date", "record_class", "tags"} < create.allowed
    assert operation_for(TASK, Action.UPDATE).needs_item and not operation_for(TAGS, Action.UPDATE).needs_item
    assert operation_for(AGENDA, Action.REPORT).read_only and not operation_for(TASK, Action.DELETE).read_only


def test_only_set_fields_become_values_and_null_clears():
    _, values = read_arguments(operation_for(TASK, Action.UPDATE), {"id": 3, "description": None, "priority": 2})
    assert values == {"description": None, "priority": 2}


def test_json_becomes_service_types():
    _, values = read_arguments(operation_for(TASK, Action.CREATE), {
        "title": "Gym", "target_date": "2026-03-02", "recurrence": {"frequency": "weekly", "interval": 2}})
    assert values["target_date"] == date(2026, 3, 2)
    assert values["recurrence"] == RecurrenceRule("weekly", 2)


def test_a_repeat_rule_keeps_the_domain_defaults():
    _, values = read_arguments(operation_for(TASK, Action.CREATE),
                               {"title": "Gym", "recurrence": {"frequency": "daily"}})
    assert values["recurrence"] == RecurrenceRule(frequency="daily")


def test_tool_schemas_are_self_contained():
    schema = tool_spec(operation_for(TASK, Action.CREATE)).parameters
    assert "$defs" not in schema and "$ref" not in str(schema)
    recurrence = schema["properties"]["recurrence"]["anyOf"][0]
    assert recurrence["properties"]["frequency"]["enum"] == ["daily", "weekly", "monthly", "yearly"]
    assert "title" in schema["properties"] and "title" not in schema["properties"]["title"]


def test_a_new_operation_becomes_a_tool_without_catalog_changes():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory)
    service.set_up_user("Tester")
    service.create(RECORD, title="Run", value=5, unit="km")

    record_units = Operation("record_units", UNITS, Action.REPORT, UnitCounts, "Units of measure in use.")
    catalog = ToolCatalog(service, operations=[record_units])

    assert [spec.name for spec in catalog.specs()] == ["today", "record_units"]
    assert catalog.call("record_units", {}).data == [["km", 1]]


def test_an_operation_needs_a_description():
    class Undocumented(UnitCounts):
        pass

    Undocumented.__doc__ = None
    with pytest.raises(TypeError, match="needs a description"):
        Operation("x", UNITS, Action.REPORT, Undocumented)
