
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
--- Registered Tables and Columns ---
Table: user_profile
  - Column: id (INTEGER)
  - Column: name (VARCHAR(30))
  - Column: email (VARCHAR(100))
  - Column: address (VARCHAR(254))
Table: tag
  - Column: id (INTEGER)
  - Column: name (VARCHAR(30))
Table: item_tag
  - Column: item_id (INTEGER)
  - Column: tag_id (INTEGER)
Table: recurrence
  - Column: id (INTEGER)
  - Column: user_id (INTEGER)
  - Column: frequency (VARCHAR(7))
  - Column: interval (INTEGER)
  - Column: end_date (DATE)
  - Column: max_occurrences (INTEGER)
  - Column: created_at (DATETIME)
  - Column: modified_at (DATETIME)
Table: item
  - Column: id (INTEGER)
  - Column: user_id (INTEGER)
  - Column: created_at (DATETIME)
  - Column: modified_at (DATETIME)
  - Column: title (VARCHAR(255))
  - Column: description (TEXT)
  - Column: item_type (VARCHAR(5))
  - Column: begin_date (DATE)
  - Column: begin_time (TIME)
  - Column: end_date (DATE)
  - Column: end_time (TIME)
  - Column: status (VARCHAR(11))
  - Column: recurrence_id (INTEGER)
Table: task
  - Column: id (INTEGER)
  - Column: priority (INTEGER)
Table: event
  - Column: id (INTEGER)
  - Column: location (VARCHAR(255))
  - Column: event_url (VARCHAR(500))
```