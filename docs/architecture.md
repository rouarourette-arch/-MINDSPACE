# Architecture

The root `main.py` owns the desktop application shell and centralized
navigation. Individual screens and feature stores live in
`frontend/modules/`; shared visual components live in `frontend/components/`.

The backend is limited to SQLAlchemy models, MySQL configuration, and services.
Alembic migrations remain separate under `migrations/`. Tests are collected
under `tests/` and run from the project root.
