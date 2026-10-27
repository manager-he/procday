from datetime import date, time

import pytest
from sqlalchemy import create_engine, inspect, select, MetaData
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

from procday.database.dbmodel import Base, Event, Item, Recurrence, Tag, Task, User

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
        "recurrence",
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
            tags=[Tag(name="work")],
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
            tags=[Tag(name="school")],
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