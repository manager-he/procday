from procday.domain.item import EVENT_STATUSES, Event
from procday.domain.kinds import EVENT
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.presentation.console.views import events as render_events
from procday.service.topics import AGENDA


def run(ctx: ConsoleContext) -> None:
    actions = {"1": ("Today's events", _today), "2": ("Agenda range", _agenda), "3": ("Add event", _add),
               "4": ("Edit event", _edit), "5": ("Change status", _status)}
    while True:
        ctx.terminal.write("\nEvents")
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


def _today(ctx):
    _show(ctx, render_events(ctx.service.list(EVENT, match="spanning")))


def _agenda(ctx):
    start = ctx.prompter.day("Start date", optional=False)
    end = ctx.prompter.day("End date", optional=False)
    items = ctx.service.report(AGENDA, start=start, end=end)
    _show(ctx, render_events([item for item in items if isinstance(item, Event)]))


def _add(ctx):
    title = ctx.prompter.text("Title")
    description = ctx.prompter.optional_text("Description") or ""
    begin_date = ctx.prompter.day("Start date")
    begin_time = ctx.prompter.clock_time("Start time") if begin_date else None
    end_date = ctx.prompter.day("End date")
    end_time = ctx.prompter.clock_time("End time") if end_date else None
    location = ctx.prompter.optional_text("Location")
    link = ctx.prompter.optional_text("Link")
    tags = _tags(ctx)
    recurrence = ctx.prompter.recurrence()
    event = ctx.service.create(EVENT, title=title, description=description, begin_date=begin_date,
                                     begin_time=begin_time, end_date=end_date, end_time=end_time,
                                     location=location, link=link, tags=tags, recurrence=recurrence)
    ctx.terminal.write(f"Created event {event.id}: {event.title}")


def _edit(ctx):
    event_id = ctx.prompter.integer("Event ID", minimum=1)
    item = ctx.service.get(EVENT, event_id)
    begin_date = ctx.prompter.day("Start date", item.begin_date)
    end_date = ctx.prompter.day("End date", item.end_date)
    fields = {"title": ctx.prompter.text("Title", item.title),
              "description": ctx.prompter.optional_text("Description", item.description),
              "begin_date": begin_date,
              "begin_time": ctx.prompter.clock_time("Start time", item.begin_time) if begin_date else None,
              "end_date": end_date,
              "end_time": ctx.prompter.clock_time("End time", item.end_time) if end_date else None,
              "location": ctx.prompter.optional_text("Location", item.location),
              "link": ctx.prompter.optional_text("Link", item.link),
              "tags": _tags(ctx, item.tags)}
    updated = ctx.service.update(EVENT, event_id, **fields)
    moved = f" (moved to a new date, now event {updated.id})" if updated.id != event_id else ""
    ctx.terminal.write(f"Updated event {event_id}{moved}.")


def _status(ctx):
    event_id = ctx.prompter.integer("Event ID", minimum=1)
    status = ctx.prompter.choice("Status", EVENT_STATUSES)
    ctx.service.update(EVENT, event_id, status=status)
    ctx.terminal.write(f"Updated event {event_id} to {status}.")


def _tags(ctx, default=None):
    raw = ctx.prompter.optional_text("Tags, comma separated", ", ".join(default or []))
    return [part.strip() for part in raw.split(",") if part.strip()] if raw else []


def _show(ctx, lines):
    for line in lines:
        ctx.terminal.write(line)
