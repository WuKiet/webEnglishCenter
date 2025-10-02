# webEnglishCenter

Management platform for the English center built on Django with PostgreSQL, Redis, and lightweight Bootstrap/HTMX frontend.

## Tech Stack

- Python 3.13 + Django 5 as the core backend.
- Django REST Framework for public APIs.
- PostgreSQL for relational data with JSONB support.
- Redis used as cache layer and Celery broker.
- Celery for background tasks such as email/SMS, payroll calculations, and exporting spreadsheets.
- django-allauth for authentication flows, django-axes for brute-force protection.
- django-filter (with Q objects) for advanced search and filtering.
- django-import-export plus pandas/xlwt/csv for data import/export.
- django-constance for runtime configuration (tuition, VAT, discount defaults); django-simple-history + django-auditlog track changes on core models.
- Frontend: Bootstrap 5.3, HTMX, Alpine.js. Optional add-ons: Select2, Flatpickr, FullCalendar, libphonenumber-js, dayjs/luxon, and TypeScript + Vite when richer JS is required.

## Quick Start

1. **Prepare tooling**
   - Install Python 3.13, PostgreSQL, and Redis locally. Docker users can simply run `docker compose up -d postgres redis` to spin up the bundled services.
   - Install Node.js if you plan to use the optional frontend tooling.
2. **Create a virtual environment and install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install --upgrade pip wheel setuptools
   pip install django==5.2.7 djangorestframework==3.16.1 psycopg2-binary==2.9.10 redis==6.4.0 celery==5.5.3 django-environ==0.12.0 django-allauth==65.11.2 django-axes==8.0.0 django-filter==25.1 django-import-export==4.3.10 django-constance==4.3.2 django-simple-history==3.10.1 django-auditlog==3.2.1 pandas==2.3.3 xlwt==1.3.0
   ```
   > Once the dependency list settles, capture it in a requirements/ folder or pyproject.toml.
3. **Configure environment variables**
   - Create a `.env` file (or inject environment variables) with `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, email credentials, etc.
   - Update `settings.py` to load from `.env` (for example with `django-environ`).
4. **Bootstrap the database**
   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```
5. **Run services**

   ```powershell
   # Django dev server
   python manage.py runserver 0.0.0.0:8000

   # Celery worker (requires Redis)
   celery -A webEnglishCenter worker -l info

   # Optional: Celery beat scheduler
   celery -A webEnglishCenter beat -l info
   ```

6. **Frontend workflow**
   - Pure Django templates with HTMX/Alpine.js work out of the box.
   - If using Vite + TypeScript, scaffold a `frontend/` directory, run `npm install`, `npm run dev`, and build assets into Django static files when ready.

## Developer Tooling

- Install pre-commit hooks once per machine:
  ```powershell
  pip install pre-commit
  pre-commit install
  pre-commit run --all-files
  ```
- Hooks include formatting/linting for Python (ruff, black, isort), typing (mypy), JS/TS (eslint, prettier), CSS (stylelint), and Django templates (djlint).
- CI runs the same suite via GitHub Actions (`.github/workflows/ci.yml`).

## Git Workflow

- Default branch: `main`.
- Feature work: `feature/<short-name>`, e.g. `feature/invoice-api`.
- Urgent fixes: `hotfix/<issue>`.
- Raise pull requests against `main` and request at least one review before merge.

## Repository Layout

- `webEnglishCenter/` - Django project package.
- `manage.py` - project CLI entry point.
- `db.sqlite3` - temporary local database; replace with PostgreSQL in production.

## Next Steps

- Pin dependencies in `requirements/` or `pyproject.toml` and wire them into Docker/CI.
- Add automated tests (pytest, coverage) and extend CI to run them.
- Harden production settings (security headers, logging, observability).
- Build initial app modules (students, teachers, schedules) and supporting APIs.

## Built-in Defaults

- Finance knobs (`DEFAULT_TUITION`, `VAT_PERCENT`, `DISCOUNT_PERCENT`) live in django-constance (database backend).
- `python manage.py migrate` seeds default groups: Admin, Hoc vu, Giao vu, Thu ngan, Quan ly tai chinh.
- Example tracked model: Student (history via django-simple-history, audits via django-auditlog).
- Seed fixtures: load demo students/teachers/courses via `python manage.py loaddata main/fixtures/seed_core.json`.
