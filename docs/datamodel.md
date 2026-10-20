
# Mysql

use docker to create mysql server

there is a container named mysql-docker with port mapping to 3306 and root pw is procnow. There are two database: test_db and my_db

```
docker start mysql-docker

# use iteractive mode to execute plain sql
docker exec -it mysql-docker mysql -u root -p
```

mysql is not vount to local folder, so db will gone if container is removed.


# Schema

[data model definition using sqlalchemy](../src/procday/model.py)

* User
* Item
* Recurrence
* Tag
* ItemTag
* Task
* Event

```
--- Database Schema Inspection ---

Table: event
  Columns:
    - id (INTEGER)
    - location (VARCHAR)
    - event_url (VARCHAR)
  Relationships (Foreign Keys):
    - id -> item.id

Table: item
  Columns:
    - id (INTEGER)
    - user_id (INTEGER)
    - created_at (DATETIME)
    - modified_at (DATETIME)
    - title (VARCHAR)
    - description (VARCHAR)
    - item_type (VARCHAR(5))
    - begin_date (DATE)
    - begin_time (TIME)
    - end_date (DATE)
    - end_time (TIME)
    - status (VARCHAR(11))
    - recurrence_id (INTEGER)
  Relationships (Foreign Keys):
    - user_id -> user_profile.id
    - recurrence_id -> recurrence.id

Table: item_tag
  Columns:
    - item_id (INTEGER)
    - tag_id (INTEGER)
  Relationships (Foreign Keys):
    - item_id -> item.id
    - tag_id -> tag.id

Table: recurrence
  Columns:
    - id (INTEGER)
    - frequency (VARCHAR(7))
    - interval (INTEGER)
    - end_date (DATE)
    - max_occurrences (INTEGER)
    - created_at (DATETIME)
    - modified_at (DATETIME)
  Relationships (Foreign Keys):
    None

Table: tag
  Columns:
    - id (INTEGER)
    - name (VARCHAR(30))
  Relationships (Foreign Keys):
    None

Table: task
  Columns:
    - id (INTEGER)
    - priority (INTEGER)
  Relationships (Foreign Keys):
    - id -> item.id

Table: user_profile
  Columns:
    - id (INTEGER)
    - name (VARCHAR(30))
    - email (VARCHAR(100))
    - address (VARCHAR(254))
  Relationships (Foreign Keys):
    None
```