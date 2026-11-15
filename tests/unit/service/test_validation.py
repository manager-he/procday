from datetime import date, time
from decimal import Decimal

import pytest

from procday.service.validation import (
    normalize_record_class,
    normalize_tag,
    normalize_tags,
    require_fields,
    require_rule,
    require_time_has_date,
    require_title,
    require_value,
)


def test_require_title_rejects_blank_and_missing():
    require_title("Write")
    with pytest.raises(ValueError):
        require_title("  ")
    with pytest.raises(ValueError):
        require_title(None)


def test_require_rule_checks_frequency_and_interval():
    require_rule("weekly", 1)
    with pytest.raises(ValueError):
        require_rule("hourly", 1)
    with pytest.raises(ValueError):
        require_rule("daily", 0)


def test_require_value_accepts_finite_decimal_only():
    require_value(Decimal("1.5"))
    with pytest.raises(ValueError):
        require_value(1.5)
    with pytest.raises(ValueError):
        require_value(Decimal("NaN"))


def test_require_time_has_date():
    require_time_has_date(None, None)
    require_time_has_date(date(2026, 3, 2), time(9, 0))
    with pytest.raises(ValueError):
        require_time_has_date(None, time(9, 0))


def test_require_fields_rejects_unknown_keys():
    require_fields({"title": "x"}, ("title",))
    with pytest.raises(ValueError):
        require_fields({"status": "x"}, ("title",))


def test_normalize_tag_strips_lowercases_and_limits_length():
    assert normalize_tag("  Food ") == "food"
    with pytest.raises(ValueError):
        normalize_tag("a" * 31)


def test_normalize_tags_drops_blanks_and_duplicates():
    assert normalize_tags([" Food ", "food", "", "Work"]) == ["food", "work"]
    assert normalize_tags(None) == []


def test_normalize_record_class_defaults_when_blank():
    assert normalize_record_class(None) == "daily record"
    assert normalize_record_class("  ") == "daily record"
    assert normalize_record_class("Work") == "work"
