from procday.domain.kinds import TASK
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.presentation.console.views import tasks as render_tasks


def run(ctx: ConsoleContext) -> None:
    actions = {"1": ("Next 7 days", _upcoming), "2": ("Due today", _due), "3": ("Add task", _add),
               "4": ("Edit task", _edit), "5": ("Complete task", _complete), "6": ("Reopen task", _reopen)}
    _menu(ctx, "Tasks", actions)


def _menu(ctx, title, actions):
    while True:
        ctx.terminal.write(f"\n{title}")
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
        ctx.terminal.write("")


def _upcoming(ctx):
    days = ctx.prompter.integer("Days ahead", 7, minimum=0)
    priority = ctx.prompter.yes_no("Sort by priority?", False)
    order = "priority" if priority else "date"
    tasks = ctx.service.list(TASK, days=days, include_undated=True, order=order)
    _show(ctx, render_tasks(tasks))


def _due(ctx):
    _show(ctx, render_tasks(ctx.service.list(TASK, days=0, by="deadline", order="priority")))


def _add(ctx):
    title = ctx.prompter.text("Title")
    description = ctx.prompter.optional_text("Description") or ""
    target_date = ctx.prompter.day("Start date")
    target_time = ctx.prompter.clock_time("Start time") if target_date else None
    ddl_date = ctx.prompter.day("Deadline")
    ddl_time = ctx.prompter.clock_time("Deadline time") if ddl_date else None
    priority = ctx.prompter.integer("Priority (lower is higher)", 4, minimum=1)
    tags = _tags(ctx)
    recurrence = ctx.prompter.recurrence()
    task = ctx.service.create(TASK, title=title, description=description, target_date=target_date,
                                   target_time=target_time, ddl_date=ddl_date, ddl_time=ddl_time,
                                   priority=priority, tags=tags, recurrence=recurrence)
    ctx.terminal.write(f"Created task {task.id}: {task.title}")


def _edit(ctx):
    task_id = ctx.prompter.integer("Task ID", minimum=1)
    item = ctx.service.get(TASK, task_id)
    fields = {"title": ctx.prompter.text("Title", item.title),
              "description": ctx.prompter.optional_text("Description", item.description),
              "target_date": ctx.prompter.day("Start date", item.target_date),
              "ddl_date": ctx.prompter.day("Deadline", item.ddl_date),
              "priority": ctx.prompter.integer("Priority", item.priority, minimum=1),
              "tags": _tags(ctx, item.tags)}
    fields["target_time"] = ctx.prompter.clock_time("Start time", item.target_time) if fields["target_date"] else None
    fields["ddl_time"] = ctx.prompter.clock_time("Deadline time", item.ddl_time) if fields["ddl_date"] else None
    updated = ctx.service.update(TASK, task_id, **fields)
    moved = f" (moved to a new date, now task {updated.id})" if updated.id != task_id else ""
    ctx.terminal.write(f"Updated task {task_id}{moved}.")


def _complete(ctx):
    task_id = ctx.prompter.integer("Task ID", minimum=1)
    task = ctx.service.update(TASK, task_id, status="completed")
    ctx.terminal.write(f"Completed task {task.id}: {task.title}")


def _reopen(ctx):
    task_id = ctx.prompter.integer("Task ID", minimum=1)
    task = ctx.service.update(TASK, task_id, status="todo")
    ctx.terminal.write(f"Reopened task {task.id}: {task.title}")


def _tags(ctx, default=None):
    raw = ctx.prompter.optional_text("Tags, comma separated", ", ".join(default or []))
    return [part.strip() for part in raw.split(",") if part.strip()] if raw else []


def _show(ctx, lines):
    for line in lines:
        ctx.terminal.write(line)
