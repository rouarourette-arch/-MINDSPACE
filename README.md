# MINDSPACE

MINDSPACE is a Python desktop productivity application built with
CustomTkinter. It brings task management, planning, focus sessions, quizzes,
and productivity reporting together in one interface.

Tasks and categories are managed in MySQL through SQLAlchemy. Focus sessions
and quiz results are also recorded for dashboard reporting. The planner
schedule, active focus state, and local focus and quiz history use JSON files
in the user's `~/.mindspace` directory.

## Features

- **Dashboard:** Daily, weekly, and monthly task statistics, status and time
  charts, focus metrics, and quiz results.
- **Tasks and categories:** Create, edit, filter, and organize tasks by
  category, category color, priority, deadline, and status. Categories can be
  managed from the Tasks page.
- **Planner:** Day, week, and month calendar views for scheduled activities.
- **Focus mode:** A countdown timer with session controls and session history.
- **Quizzes:** Question-by-question quizzes with answer feedback, scores, and
  results.
- **Quiz progress:** Review saved quiz attempts and performance.

## Technologies

- Python
- CustomTkinter and Tkinter
- MySQL with SQLAlchemy and PyMySQL
- Alembic for database migrations
- `python-dotenv` for loading local environment configuration

## Project structure

```text
MINDSPACE/
├── backend/
│   ├── __init__.py
│   ├── database/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── connection.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── category_model.py
│   │   ├── enums.py
│   │   ├── focus_session_model.py
│   │   ├── planner_event_model.py
│   │   ├── question_model.py
│   │   ├── quiz_model.py
│   │   ├── quiz_result_model.py
│   │   ├── relationships.py
│   │   ├── task_model.py
│   │   └── user_model.py
│   └── services/
│       ├── __init__.py
│       ├── category_defaults.py
│       └── database_service.py
├── docs/
│   └── architecture.md
├── frontend/
│   ├── __init__.py
│   ├── assets/
│   │   └── README.md
│   ├── components/
│   │   ├── __init__.py
│   │   ├── page.py
│   │   └── ui_components.py
│   └── modules/
│       ├── __init__.py
│       ├── categories/
│       │   ├── __init__.py
│       │   └── category_manager.py
│       ├── dashboard/
│       │   ├── __init__.py
│       │   ├── dashboard_page.py
│       │   └── welcome_page.py
│       ├── focus/
│       │   ├── __init__.py
│       │   ├── focus_mode.py
│       │   └── focus_page.py
│       ├── planner/
│       │   ├── __init__.py
│       │   ├── planner.py
│       │   └── planner_page.py
│       ├── quiz/
│       │   ├── __init__.py
│       │   ├── engine.py
│       │   ├── launcher.py
│       │   ├── progress_page.py
│       │   ├── quiz_data.py
│       │   ├── quiz_page.py
│       │   ├── README.md
│       │   └── storage.py
│       └── tasks/
│           ├── __init__.py
│           └── tasks_page.py
├── migrations/
│   ├── versions/
│   │   ├── 3832b3a71dd9_initial_migration.py
│   │   ├── b7e2c1a4d6f9_add_task_completed_at.py
│   │   └── c4a8e21f7b30_add_category_color_created_at.py
│   ├── env.py
│   ├── README.md
│   └── script.py.mako
├── tests/
│   ├── test_connection.py
│   ├── test_database_features.py
│   ├── test_gui_migration.py
│   └── test_quiz_engine.py
├── .env.example
├── .gitignore
├── alembic.ini
├── main.py
├── README.md
└── requirements.txt
```

The local `.env` file and runtime JSON data are not part of this project tree.

## Prerequisites

- Python installed with the `py` launcher available.
- A running MySQL server and a database account with permission to use the
  MINDSPACE database.
- Windows PowerShell for the commands below.

## Installation

Run these commands from the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

## MySQL and environment setup

Create the database in MySQL before applying the migrations. For example:

```sql
CREATE DATABASE mindspace_db CHARACTER SET utf8mb4;
```

Create or select a MySQL account that can access this database. Copy the
environment template and edit the local copy with your connection settings:

```powershell
Copy-Item .env.example .env
```

Set the values for `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and
`DB_NAME` in `.env`. The example file contains placeholder values; replace
them locally. Do not commit `.env` or put real credentials in documentation.

## Database migrations

Run migrations from the project root after configuring MySQL:

```powershell
py -m alembic -c alembic.ini upgrade head
```

To check the database's current migration revision:

```powershell
py -m alembic -c alembic.ini current
```

## Run the application

From the project root:

```powershell
py main.py
```

## Run tests

From the project root:

```powershell
py -B -m unittest discover -s tests -v
```
