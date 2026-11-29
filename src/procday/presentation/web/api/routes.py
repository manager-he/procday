"""HTTP endpoints. Each one turns its input into one service call and returns the result; the service
decides everything else."""

from datetime import date
from typing import Annotated, Any, List, Literal, Optional

from fastapi import APIRouter, Depends, Request, status

from procday.domain.errors import NotFoundError
from procday.domain.kinds import ALL_KINDS, EVENT, RECORD, REMINDER, TASK, ItemKind
from procday.presentation.web.api.schemas import (
    AgendaEntry,
    ConfirmationRequiredOut,
    ConfirmedOut,
    ConfirmIn,
    DayAgendaOut,
    EventCreate,
    EventOut,
    EventUpdate,
    In,
    MonthlyOverviewOut,
    Out,
    RecordCreate,
    RecordOut,
    RecordUpdate,
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
    TagCount,
    TagRename,
    TagRenameOut,
    TaskCreate,
    TaskOut,
    TaskStatus,
    TaskUpdate,
    TodayOut,
    UnitCount,
    UserIn,
    UserOut,
    WeeklySummaryOut,
)
from procday.service.interface import ServiceInterface
from procday.service.topics import (
    AGENDA,
    DAILY_AGENDA,
    MONTHLY_OVERVIEW,
    TAGS,
    UNITS,
    WEEKLY_SUMMARY,
)
from procday.service.vocabulary import (
    EVENT_MATCHES,
    RECORD_ORDERS,
    TASK_LIST_BY,
    TASK_ORDERS,
)


def get_service(request: Request) -> ServiceInterface:
    return request.app.state.service


ServiceDep = Annotated[ServiceInterface, Depends(get_service)]
router = APIRouter(prefix="/api")


# Calls the service may hold for the user's yes answer 428 instead of running (see /api/confirmations).
MAY_ASK = {status.HTTP_428_PRECONDITION_REQUIRED: {"model": ConfirmationRequiredOut,
                                                   "description": "Held until the user confirms"}}


def _given(**filters: Any) -> dict[str, Any]:
    """Only the query parameters the client sent, so the service applies its own defaults."""
    return {name: value for name, value in filters.items() if value is not None}


@router.get("/today", tags=["user"], operation_id="get_today")
def today(service: ServiceDep) -> TodayOut:
    return TodayOut(today=service.today())


# User.
@router.get("/user", tags=["user"])
def get_user(service: ServiceDep) -> UserOut:
    user = service.user()
    if user is None:
        raise NotFoundError("no user yet; set one up first")
    return UserOut.model_validate(user)


@router.post("/user", tags=["user"], status_code=status.HTTP_201_CREATED)
def set_up_user(body: UserIn, service: ServiceDep) -> UserOut:
    return UserOut.model_validate(service.set_up_user(body.name, body.email, body.address))


# Get, create, update, and delete are the same for every item kind.
def _item_routes(kind: ItemKind, path: str, create: type[In], update: type[In], out: type[Out]) -> None:
    name = kind.label

    @router.get(f"/{path}/{{item_id}}", tags=[path], response_model=out, operation_id=f"get_{name}")
    def get_item(item_id: int, service: ServiceDep):
        return out.model_validate(service.get(kind, item_id))

    @router.post(f"/{path}", tags=[path], response_model=out, status_code=status.HTTP_201_CREATED,
                 operation_id=f"create_{name}")
    def create_item(body: create, service: ServiceDep):  # type: ignore[valid-type]
        return out.model_validate(service.create(kind, **body.to_service()))

    @router.patch(f"/{path}/{{item_id}}", tags=[path], response_model=out, operation_id=f"update_{name}",
                  responses=MAY_ASK)
    def update_item(item_id: int, body: update, service: ServiceDep):  # type: ignore[valid-type]
        return out.model_validate(service.update(kind, item_id, **body.to_service()))

    @router.delete(f"/{path}/{{item_id}}", tags=[path], response_model=out, operation_id=f"delete_{name}",
                   responses=MAY_ASK)
    def delete_item(item_id: int, service: ServiceDep):
        return out.model_validate(service.delete(kind, item_id))


_item_routes(TASK, "tasks", TaskCreate, TaskUpdate, TaskOut)
_item_routes(EVENT, "events", EventCreate, EventUpdate, EventOut)
_item_routes(REMINDER, "reminders", ReminderCreate, ReminderUpdate, ReminderOut)
_item_routes(RECORD, "records", RecordCreate, RecordUpdate, RecordOut)


# Lists: each kind has its own filters.
@router.get("/tasks", tags=["tasks"], operation_id="list_tasks")
def list_tasks(service: ServiceDep, start: Optional[date] = None, end: Optional[date] = None,
               days: Optional[int] = None, by: Optional[Literal[*TASK_LIST_BY]] = None,
               include_undated: Optional[bool] = None, include_past_unfinished: Optional[bool] = None,
               status: Optional[TaskStatus] = None, order: Optional[Literal[*TASK_ORDERS]] = None) -> List[TaskOut]:
    filters = _given(start=start, end=end, days=days, by=by, include_undated=include_undated,
                     include_past_unfinished=include_past_unfinished, status=status, order=order)
    return [TaskOut.model_validate(task) for task in service.list(TASK, **filters)]


@router.get("/events", tags=["events"], operation_id="list_events")
def list_events(service: ServiceDep, start: Optional[date] = None, end: Optional[date] = None,
                match: Optional[Literal[*EVENT_MATCHES]] = None) -> List[EventOut]:
    filters = _given(start=start, end=end, match=match)
    return [EventOut.model_validate(event) for event in service.list(EVENT, **filters)]


@router.get("/reminders", tags=["reminders"], operation_id="list_reminders")
def list_reminders(service: ServiceDep, include_finished: Optional[bool] = None,
                   tag: Optional[str] = None) -> List[ReminderOut]:
    filters = _given(include_finished=include_finished, tag=tag)
    return [ReminderOut.model_validate(reminder) for reminder in service.list(REMINDER, **filters)]


@router.get("/records", tags=["records"], operation_id="list_records")
def list_records(service: ServiceDep, start: date, end: date, tag: Optional[str] = None,
                 order: Optional[Literal[*RECORD_ORDERS]] = None) -> List[RecordOut]:
    filters = _given(start=start, end=end, tag=tag, order=order)
    return [RecordOut.model_validate(record) for record in service.list(RECORD, **filters)]


# Items come back Timed; `item_kind` picks the output shape where a result can hold several kinds.
_ITEM_OUT: dict[str, type[Out]] = {TASK.name: TaskOut, EVENT.name: EventOut, REMINDER.name: ReminderOut,
                                   RECORD.name: RecordOut}


def _item(item: Any) -> Out:
    return _ITEM_OUT[item.item_kind.name].model_validate(item)


# Reports.

@router.get("/reports/agenda", tags=["reports"], operation_id="get_agenda")
def agenda(service: ServiceDep, start: date, end: date) -> List[AgendaEntry]:
    return [_item(item) for item in service.report(AGENDA, start=start, end=end)]


@router.get("/reports/daily-agenda", tags=["reports"], operation_id="get_daily_agenda")
def daily_agenda(service: ServiceDep, start: date, end: date) -> List[DayAgendaOut]:
    days = service.report(DAILY_AGENDA, start=start, end=end)
    return [DayAgendaOut(day=d.day, entries=[_item(item) for item in d.entries]) for d in days]


@router.get("/reports/weekly-summary", tags=["reports"], operation_id="get_weekly_summary")
def weekly_summary(service: ServiceDep, reference_date: Optional[date] = None) -> WeeklySummaryOut:
    return WeeklySummaryOut.model_validate(service.report(WEEKLY_SUMMARY, **_given(reference_date=reference_date)))


@router.get("/reports/monthly-overview", tags=["reports"], operation_id="get_monthly_overview")
def monthly_overview(service: ServiceDep, year: int, month: int) -> MonthlyOverviewOut:
    return MonthlyOverviewOut.model_validate(service.report(MONTHLY_OVERVIEW, year=year, month=month))


# Tags.
_KIND_BY_LABEL = {kind.label: kind for kind in ALL_KINDS}


@router.get("/tags", tags=["tags"], operation_id="list_tags")
def list_tags(service: ServiceDep,
              kind: Optional[Literal[*_KIND_BY_LABEL]] = None) -> List[TagCount]:
    counts = service.report(TAGS, **_given(kind=_KIND_BY_LABEL.get(kind) if kind else None))
    return [TagCount(name=name, count=count) for name, count in counts]


@router.get("/units", tags=["records"], operation_id="list_units")
def list_units(service: ServiceDep) -> List[UnitCount]:
    return [UnitCount(name=name, count=count) for name, count in service.report(UNITS)]


# `:path` lets a tag hold a slash: Starlette decodes %2F before routing.
@router.patch("/tags/{name:path}", tags=["tags"], operation_id="rename_tag", responses=MAY_ASK)
def rename_tag(name: str, body: TagRename, service: ServiceDep) -> TagRenameOut:
    return TagRenameOut(renamed=service.rename_tag(name, body.new_name))


# Confirmation.
@router.post("/confirmations", tags=["confirmations"], operation_id="confirm")
def confirm(body: ConfirmIn, service: ServiceDep) -> ConfirmedOut:
    """Run a call the service held (a 428 answer) after the user said yes. A token works once and expires."""
    result = service.confirm(body.token)
    return TagRenameOut(renamed=result) if isinstance(result, int) else _item(result)
