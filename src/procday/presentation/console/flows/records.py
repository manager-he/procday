from procday.domain.kinds import RECORD
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.presentation.console.views import records as render_records, tag_list
from procday.service.topics import TAGS


def run(ctx: ConsoleContext) -> None:
    actions = {"1": ("Add record", _add), "2": ("List records", _list), "3": ("Edit record", _edit),
               "4": ("Delete record", _delete), "5": ("List tags", _tags), "6": ("Rename tag", _rename)}
    while True:
        ctx.terminal.write("\nRecords")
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


def _add(ctx):
    title = ctx.prompter.text("Title")
    value = ctx.prompter.decimal("Value")
    unit = ctx.prompter.text("Unit")
    record_date = ctx.prompter.day("Date (empty for today)")
    record_class = ctx.prompter.optional_text("Class")
    tags = _split_tags(ctx)
    item = ctx.service.create(RECORD, title=title, value=value, unit=unit, record_date=record_date,
                                     record_class=record_class, tags=tags)
    ctx.terminal.write(f"Created record {item.id}: {item.title} {item.value} {item.unit}")


def _list(ctx):
    start = ctx.prompter.day("Start date", optional=False)
    end = ctx.prompter.day("End date", optional=False)
    tag = ctx.prompter.optional_text("Filter by tag")
    _show(ctx, render_records(ctx.service.list(RECORD, start=start, end=end, tag=tag)))


def _edit(ctx):
    item_id = ctx.prompter.integer("Record ID", minimum=1)
    item = ctx.service.get(RECORD, item_id)
    fields = {"title": ctx.prompter.text("Title", item.title),
              "value": ctx.prompter.decimal("Value", item.value),
              "unit": ctx.prompter.text("Unit", item.unit),
              "record_date": ctx.prompter.day("Date", item.begin_date, optional=False),
              "record_class": ctx.prompter.optional_text("Class", item.record_class),
              "description": ctx.prompter.optional_text("Description", item.description),
              "tags": _split_tags(ctx, item.tags)}
    ctx.service.update(RECORD, item_id, **fields)
    ctx.terminal.write(f"Updated record {item_id}.")


def _delete(ctx):
    item_id = ctx.prompter.integer("Record ID", minimum=1)
    if ctx.prompter.yes_no(f"Delete record {item_id}?", False):
        ctx.service.delete(RECORD, item_id)
        ctx.terminal.write(f"Deleted record {item_id}.")


def _tags(ctx):
    for line in tag_list(ctx.service.report(TAGS, kind=RECORD)):
        ctx.terminal.write(line)


def _rename(ctx):
    old = ctx.prompter.text("Current tag")
    new = ctx.prompter.text("New tag")
    ctx.terminal.write("Renaming applies to tasks, events, and reminders too.")
    changed = ctx.service.rename_tag(old, new)
    ctx.terminal.write(f"Renamed tag on {changed} item(s).")


def _split_tags(ctx, default=None):
    value = ctx.prompter.optional_text("Tags, comma separated", ", ".join(default or []))
    return [part.strip() for part in value.split(",") if part.strip()] if value else []


def _show(ctx, lines):
    for line in lines:
        ctx.terminal.write(line)
