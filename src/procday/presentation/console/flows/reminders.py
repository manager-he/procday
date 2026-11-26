from procday.domain.kinds import REMINDER
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.presentation.console.views import reminders as render_reminders


def run(ctx: ConsoleContext) -> None:
    actions = {"1": ("List reminders", _list), "2": ("Add reminder", _add), "3": ("Edit reminder", _edit),
               "4": ("Finish reminder", _finish), "5": ("Reopen reminder", _reopen),
               "6": ("Delete reminder", _delete)}
    while True:
        ctx.terminal.write("\nReminders")
        for key, (label, _) in actions.items():
            ctx.terminal.write(f"  {key}  {label}")
        ctx.terminal.write("  b  Back")
        try:
            choice = ctx.prompter.choice("Select", (*actions, "b"))
        except CancelFlow:
            return
        if choice == "b":
            return
        try:
            actions[choice][1](ctx)
        except CancelFlow:
            ctx.terminal.write("Cancelled.")


def _list(ctx):
    include_finished = ctx.prompter.yes_no("Include finished?", False)
    tag = ctx.prompter.optional_text("Filter by tag")
    reminders = ctx.service.list(REMINDER, include_finished=include_finished, tag=tag)
    _show(ctx, render_reminders(reminders))


def _add(ctx):
    title = ctx.prompter.text("Title")
    description = ctx.prompter.optional_text("Description") or ""
    begin_date = ctx.prompter.day("Date")
    begin_time = ctx.prompter.clock_time("Time") if begin_date else None
    tags = _tags(ctx)
    item = ctx.service.create(REMINDER, title=title, description=description,
                                       begin_date=begin_date, begin_time=begin_time, tags=tags)
    ctx.terminal.write(f"Created reminder {item.id}: {item.title}")


def _edit(ctx):
    reminder_id = ctx.prompter.integer("Reminder ID", minimum=1)
    item = ctx.service.get(REMINDER, reminder_id)
    begin_date = ctx.prompter.day("Date", item.begin_date)
    fields = {"title": ctx.prompter.text("Title", item.title),
              "description": ctx.prompter.optional_text("Description", item.description),
              "begin_date": begin_date,
              "begin_time": ctx.prompter.clock_time("Time", item.begin_time) if begin_date else None,
              "tags": _tags(ctx, item.tags)}
    ctx.service.update(REMINDER, reminder_id, **fields)
    ctx.terminal.write(f"Updated reminder {reminder_id}.")


def _finish(ctx):
    reminder_id = ctx.prompter.integer("Reminder ID", minimum=1)
    ctx.service.update(REMINDER, reminder_id, status="completed")
    ctx.terminal.write(f"Finished reminder {reminder_id}.")


def _reopen(ctx):
    reminder_id = ctx.prompter.integer("Reminder ID", minimum=1)
    ctx.service.update(REMINDER, reminder_id, status="todo")
    ctx.terminal.write(f"Reopened reminder {reminder_id}.")


def _delete(ctx):
    reminder_id = ctx.prompter.integer("Reminder ID", minimum=1)
    if ctx.prompter.yes_no(f"Delete reminder {reminder_id}?", False):
        ctx.service.delete(REMINDER, reminder_id)
        ctx.terminal.write(f"Deleted reminder {reminder_id}.")


def _tags(ctx, default=None):
    raw = ctx.prompter.optional_text("Tags, comma separated", ", ".join(default or []))
    return [part.strip() for part in raw.split(",") if part.strip()] if raw else []


def _show(ctx, lines):
    for line in lines:
        ctx.terminal.write(line)
