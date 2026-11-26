from datetime import date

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
            if choice == "1":
                default = date.today()
                reference = ctx.prompter.day("Reference date", default, optional=False)
                lines = weekly_summary(ctx.service.report(WEEKLY_SUMMARY, reference_date=reference))
            else:
                today = date.today()
                month_start = date(today.year, today.month, 1)
                previous = month_start.fromordinal(month_start.toordinal() - 1)
                year, month = ctx.prompter.month("Month", previous)
                lines = recorder_overview(ctx.service.report(MONTHLY_OVERVIEW, year=year, month=month))
            for line in lines:
                ctx.terminal.write(line)
        except CancelFlow:
            ctx.terminal.write("Cancelled.")
