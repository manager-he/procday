from datetime import date
from decimal import Decimal

import pytest

from procday.presentation.console.prompts import CancelFlow, Prompter


class Script:
    def __init__(self, values):
        self.values = iter(values)
        self.output = []

    def read(self, _prompt):
        return next(self.values)

    def write(self, text):
        self.output.append(text)


def test_typed_prompts_retry_invalid_values_and_accept_valid_values():
    script = Script(["bad", "2026-11-15", "nope", "2.5"])
    prompts = Prompter(script.read, script.write)

    assert prompts.day("Date") == date(2026, 11, 15)
    assert prompts.decimal("Amount") == Decimal("2.5")
    assert script.output == ["Enter a date as YYYY-MM-DD.", "Enter a finite number."]


def test_optional_prompt_uses_default_and_dash_clears():
    script = Script(["", "-"])
    prompts = Prompter(script.read, script.write)

    assert prompts.optional_text("Description", "Keep this") == "Keep this"
    assert prompts.optional_text("Description", "Clear this") is None


def test_cancel_token_aborts_current_flow():
    prompts = Prompter(lambda _prompt: ":cancel", lambda _text: None)
    with pytest.raises(CancelFlow):
        prompts.text("Title")
