from datetime import date, time
from decimal import Decimal

import pytest
from sqlalchemy import MetaData, create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from procday.database.dbmodel import (
    Base,
    Event,
    Item,
    Recorder,
    Recurrence,
    Reminder,
    Tag,
    Task,
    User,
)

MYSQL_URL = "mysql+pymysql://root:procnow@localhost:3306/test_db"

@pytest.fixture
def engine():
    try:
        engine = create_engine(MYSQL_URL)
        with engine.connect() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            metadata = MetaData()
            metadata.reflect(bind=connection)
            metadata.drop_all(connection)
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
            print("MySQL is running. Using MySQL test_db for tests. Clean before use")
            
    except OperationalError:
        print("MySQL connection failed. Falling back to SQLite.")
        engine = create_engine("sqlite://")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_build_tables(engine):
    assert set(inspect(engine).get_table_names()) == {
        "event",
        "item",
        "item_tag",
        "recorder",
        "recurrence",
        "reminder",
        "tag",
        "task",
        "user_profile",
    }

def test_inspect_tables(engine):
    inspector = inspect(engine)

    # 3. Get all table names
    table_names = inspector.get_table_names()

    print("--- Database Schema Inspection ---")

    for table_name in table_names:
        print(f"\nTable: {table_name}")
        
        # 4. Inspect columns
        print("  Columns:")
        columns = inspector.get_columns(table_name)
        for col in columns:
            print(f"    - {col['name']} ({col['type']})")
            
        # 5. Inspect relationships (Foreign Keys)
        print("  Relationships (Foreign Keys):")
        foreign_keys = inspector.get_foreign_keys(table_name)
        if not foreign_keys:
            print("    None")
        else:
            for fk in foreign_keys:
                constrained_cols = ", ".join(fk['constrained_columns'])
                referred_table = fk['referred_table']
                referred_cols = ", ".join(fk['referred_columns'])
                print(f"    - {constrained_cols} -> {referred_table}.{referred_cols}")
                

def test_insert(engine):
    with Session(engine) as session:
        gene = User(name="Gene")
        session.add(gene)
        session.flush()

        task1 = Task(
            user_id=gene.id,
            title="Review notes",
            item_type="task",
            begin_date=date(2026, 10, 19),
            priority=1
        )
        task2 = Task(
            user_id=gene.id,
            title="Meet with friends",
            item_type="task",
            begin_date=date(2026, 10, 20),
            priority=4
        )

        session.add_all([task1, task2])
        session.commit()

    session = Session(engine)
    stmt = select(Task).where(Task.title == "Meet with friends")
    task2 = session.scalars(stmt).one()
    assert task2.begin_date == date(2026, 10, 20)
    assert task2.tags == []
    assert task2.recurrence == None
    session.close()
    # print(task2.created_at) # for sqlite, this is wrong


def test_insert_item_with_recurrence_and_tag(engine):
    with Session(engine) as session:
        spongebob = User(name="spongebob")
        session.add(spongebob)
        session.flush()

        item = Task(
            user_id=spongebob.id,
            title="Review notes",
            description="Prepare for the exam",
            item_type="task",
            status="todo",
            recurrence=Recurrence(user_id=spongebob.id),
            tags=[Tag(name="work", user_id=spongebob.id)],
            priority=1,
        )
        user_id = spongebob.id
        session.add(item)
        session.commit()

        item_id = item.id

    with Session(engine) as session:
        saved_item = session.get(Task, item_id)

        assert saved_item is not None
        assert saved_item.title == "Review notes"
        assert saved_item.user_id == user_id
        assert saved_item.recurrence is not None
        assert saved_item.recurrence.frequency == "weekly"
        assert saved_item.recurrence.user_id == user_id
        assert [tag.name for tag in saved_item.tags] == ["work"]


def test_user_workflow(engine):
    event_date = date(2026, 10, 20)

    with Session(engine) as session:
        user = User(name="spongebob", email="spongebob@example.com")
        session.add(user)
        session.flush()
        recurrence = Recurrence(user_id=user.id, frequency="weekly", interval=1)
        session.add_all([user, recurrence])
        session.flush()

        task = Task(
            user_id=user.id,
            title="Review notes",
            description="Prepare for the exam",
            item_type="task",
            status="todo",
            begin_date=event_date,
            begin_time=time(9, 0),
            recurrence=recurrence,
            priority=1,
            tags=[Tag(name="school", user_id=user.id)],
        )
        event = Event(
            user_id=user.id,
            title="Study group",
            description="Meet with the study group",
            item_type="event",
            status="todo",
            begin_date=event_date,
            begin_time=time(14, 0),
            location="Library",
            event_url="https://example.com/study-group",
        )
        session.add_all([task, event])
        session.commit()
        task_id = task.id
        event_id = event.id
        recurrence_id = recurrence.id

        matching_items = session.scalars(
            select(Item)
            .join(Item.tags)
            .where(
                Item.begin_date == event_date,
                Item.status == "todo",
                Tag.name == "school",
            )
        ).all()
        assert [item.title for item in matching_items] == ["Review notes"]

        task.status = "completed"
        task.title = "Review notes (done)"
        session.commit()

        todo_items = session.scalars(
            select(Item).where(Item.begin_date == event_date, Item.status == "todo")
        ).all()
        completed_task = session.get(Task, task_id)
        assert [item.id for item in todo_items] == [event_id]
        assert completed_task is not None
        assert completed_task.title == "Review notes (done)"

        session.delete(session.get(Recurrence, recurrence_id))
        session.commit()

        assert session.get(Task, task_id) is None
        assert session.get(Event, event_id) is not None


def test_reminder_is_item_subclass_with_optional_date(engine):
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        reminder = Reminder(user_id=user.id, title="Buy fruit", tags=[Tag(name="shopping", user_id=user.id)])
        session.add(reminder)
        session.commit()
        reminder_id = reminder.id

    with Session(engine) as session:
        loaded = session.scalars(select(Item).where(Item.id == reminder_id)).one()
        assert isinstance(loaded, Reminder)
        assert loaded.begin_date is None
        assert loaded.begin_time is None
        assert loaded.status == "todo"
        assert [tag.name for tag in loaded.tags] == ["shopping"]


def test_reminder_can_be_finished_with_date_and_time(engine):
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        reminder = Reminder(
            user_id=user.id,
            title="Wash beddings",
            begin_date=date(2026, 11, 8),
            begin_time=time(18, 0),
            status="completed",
        )
        session.add(reminder)
        session.commit()
        reminder_id = reminder.id

    with Session(engine) as session:
        loaded = session.get(Reminder, reminder_id)
        assert loaded.status == "completed"
        assert loaded.begin_date == date(2026, 11, 8)
        assert loaded.begin_time == time(18, 0)


def test_recorder_stores_value_unit_date_and_tags(engine):
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        recorder = Recorder(
            user_id=user.id,
            title="Lunch",
            value=Decimal("12.50"),
            unit="USD",
            begin_date=date(2026, 10, 15),
            tags=[Tag(name="food", user_id=user.id)],
        )
        session.add(recorder)
        session.commit()
        recorder_id = recorder.id

    with Session(engine) as session:
        loaded = session.get(Recorder, recorder_id)
        assert loaded.value == Decimal("12.50")
        assert loaded.unit == "USD"
        assert loaded.begin_date == date(2026, 10, 15)
        assert [tag.name for tag in loaded.tags] == ["food"]


def test_recorder_monthly_total_by_tag(engine):
    records = [
        ("Lunch", Decimal("12.50"), date(2026, 10, 15), "food"),
        ("Groceries", Decimal("6.00"), date(2026, 10, 20), "food"),
        ("Dinner", Decimal("30.00"), date(2026, 11, 2), "food"),
        ("Bus", Decimal("5.00"), date(2026, 10, 3), "transport"),
    ]
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        tags = {name: Tag(name=name, user_id=user.id) for name in {tag for *_, tag in records}}
        session.add_all(
            Recorder(
                user_id=user.id,
                title=title,
                value=value,
                unit="USD",
                begin_date=day,
                tags=[tags[tag]],
            )
            for title, value, day, tag in records
        )
        session.commit()

    with Session(engine) as session:
        total = session.scalar(
            select(func.sum(Recorder.value))
            .join(Recorder.tags)
            .where(
                Recorder.begin_date >= date(2026, 10, 1),
                Recorder.begin_date < date(2026, 11, 1),
                Tag.name == "food",
            )
        )
        assert Decimal(str(total)) == Decimal("18.50")


@pytest.mark.parametrize("missing", ["value", "unit"])
def test_recorder_requires_value_and_unit(engine, missing):
    fields = {"title": "Bad record", "value": Decimal("1"), "unit": "min"}
    fields[missing] = None
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        session.add(Recorder(user_id=user.id, **fields))
        with pytest.raises(IntegrityError):
            session.commit()


def test_recorder_class_defaults_to_daily_record(engine):
    with Session(engine) as session:
        user = User(name="Gene")
        session.add(user)
        session.flush()
        plain = Recorder(user_id=user.id, title="Water", value=Decimal("2"), unit="L")
        money = Recorder(
            user_id=user.id,
            title="Lunch",
            value=Decimal("12.50"),
            unit="USD",
            record_class="money spend",
        )
        session.add_all([plain, money])
        session.commit()
        plain_id, money_id = plain.id, money.id

    with Session(engine) as session:
        assert session.get(Recorder, plain_id).record_class == "daily record"
        assert session.get(Recorder, money_id).record_class == "money spend"