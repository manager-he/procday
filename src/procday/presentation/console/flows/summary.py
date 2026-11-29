from datetime import date, timedelta

from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.presentation.console.views import recorder_overview, weekly_summary
from procday.service.topics import MONTHLY_OVERVIEW, WEEKLY_SUMMARY


def run(ctx: ConsoleContext) -> None:
    while True:
        ctx.terminal.write("\nSummaries\n  1  Weekly task summary\n  2  Monthly record overview\n  b  Back")
        try:
            choice = ctx.prompter.choice("Select", ("1", "2", "b"))
        except CancelFlow:
            return
        if choice == "b":
            return
        try:
            today = ctx.service.today()
            if choice == "1":
                reference = ctx.prompter.day("Reference date", today, optional=False)
                lines = weekly_summary(ctx.service.report(WEEKLY_SUMMARY, reference_date=reference))
            else:
                year, month = ctx.prompter.month("Month", _last_month(today))
                lines = recorder_overview(ctx.service.report(MONTHLY_OVERVIEW, year=year, month=month))
            for line in lines:
                ctx.terminal.write(line)
        except CancelFlow:
            ctx.terminal.write("Cancelled.")


def _last_month(today: date) -> date:
    """A day in the month before `today`'s: the overview usually looks back at a finished month."""
    return today.replace(day=1) - timedelta(days=1)
