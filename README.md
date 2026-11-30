# Student Attendance Monitoring and Shortage Prediction System

A MySQL-first college DBMS project with a Flask web interface for student, faculty, subject, enrollment, attendance analytics, shortage prediction, and printable/CSV reports. MySQL 8+ is the system of record; the application rejects SQLite URLs.

## Objectives

- Demonstrate a normalized relational schema with keys, constraints, indexes, views, and integrity triggers.
- Provide role-scoped management and attendance analytics for administrators, faculty, and students.
- Calculate shortage and future-attendance scenarios transparently from MySQL records.
- Demonstrate parameterized SQL, transactions, aggregation, joins, nested queries, and CSV reporting.

## Features

- Password-hashed authentication, signed sessions, role authorization, CSRF-protected state-changing forms.
- Admin student, faculty, subject, and enrollment management.
- Admin, faculty, and student dashboards with MySQL-backed charts and subject-level attendance analysis.
- Configurable shortage threshold (default `75%`), recovery calculation, risk classification, and non-guaranteed future scenarios.
- Student, subject-wise, shortage, and date-wise reports; search and date/student/subject filters; CSV download and print layout.
- Schema and migrations for MySQL 8+, sample data, Mermaid ER diagram, and DBMS audit documentation.

## Technology

- MySQL 8+ / InnoDB
- Python (tested with Python 3.13)
- Flask, Flask-Login, Flask-WTF, Flask-SQLAlchemy, Flask-Migrate / Alembic
- PyMySQL, Jinja templates, HTML, CSS, JavaScript, Chart.js 4
- pytest

## Project layout

```text
app/                    Flask app, models, auth, management, analytics, reports
dbms_docs/              ER, schema, relationships, normalization, SQL, sample-data notes
migrations/             Alembic revisions
sql/                    Parameterized MySQL query catalogs
static/css/app.css      Responsive UI and print styles
templates/              Jinja pages
tests/                  Unit, authorization, SQL-catalog and report tests
schema.sql              Fresh-install database schema, triggers and attendance view
sample_data.sql         Small demonstration dataset
run.py                  Flask entry point
```

## ER diagram

```mermaid
erDiagram
    USERS ||--o| STUDENTS : "has profile"
    USERS ||--o| FACULTY : "has profile"
    FACULTY ||--o{ SUBJECTS : teaches
    STUDENTS ||--o{ ENROLLMENTS : registers
    SUBJECTS ||--o{ ENROLLMENTS : includes
    SUBJECTS ||--o{ CLASS_SESSIONS : schedules
    ENROLLMENTS ||--o{ ATTENDANCE : records
    CLASS_SESSIONS ||--o{ ATTENDANCE : has
```

The full entity attributes, constraints, and relationship details are in [dbms_docs/ER_DIAGRAM.md](dbms_docs/ER_DIAGRAM.md), [dbms_docs/SCHEMA.md](dbms_docs/SCHEMA.md), and [dbms_docs/RELATIONSHIPS.md](dbms_docs/RELATIONSHIPS.md).

## Database schema and normalization

The seven InnoDB tables are `users`, `students`, `faculty`, `subjects`, `enrollments`, `class_sessions`, and `attendance`. `v_student_subject_attendance` provides one aggregated row per enrollment. Surrogate primary keys, unique business keys, foreign keys, `NOT NULL`, enum domains, and range `CHECK` constraints maintain the modeled data. MySQL triggers prevent an attendance record from pairing an enrollment and class session from different subjects, and prevent role/profile mismatches.

The schema is designed to satisfy 1NF, 2NF, and 3NF for the project’s modeled attributes: profiles, subjects, enrollment facts, scheduled sessions, and attendance facts are stored separately. See [dbms_docs/NORMALIZATION.md](dbms_docs/NORMALIZATION.md) for the reasoning and caveats.

## SQL and DBMS concepts implemented

- `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `WHERE`, `ORDER BY`, `LIKE`, `COUNT`, `COUNT(DISTINCT)`.
- `INNER JOIN`, `LEFT JOIN`, scalar and correlated subqueries, `EXISTS`, `GROUP BY`, `HAVING`, `SUM`, `CASE`, `NULLIF`, and SQL views.
- InnoDB primary/foreign keys, unique constraints, checks, explicit secondary indexes, and database triggers for cross-table invariants.
- Multi-statement account/profile creation uses one SQLAlchemy session transaction and commits once. Integrity failures roll back the unit of work. Alembic uses database transactions for migrations.
- SQL values are passed as bound parameters through SQLAlchemy `text()`; query identifiers and report types are chosen from fixed server-side catalogs.
- No stored procedure is included: the application already performs the relevant transaction-aware operations, so a procedure would add duplication rather than a useful database guarantee.

Canonical catalogs: [sql/management_queries.sql](sql/management_queries.sql), [sql/analytics_queries.sql](sql/analytics_queries.sql), and [sql/reports_queries.sql](sql/reports_queries.sql). See [dbms_docs/IMPORTANT_SQL.md](dbms_docs/IMPORTANT_SQL.md).

## Windows and VS Code setup

1. Install MySQL 8+ and Python. In VS Code, open this project folder and use **Terminal → New Terminal** (PowerShell). The configured database account needs the database/table/view/trigger creation, ALTER, and DML privileges required by the schema and migrations.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` for the remaining commands.
3. Copy the environment template and edit it:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `DATABASE_URL` to a MySQL account with permission to create the database, and set `FLASK_SECRET_KEY` to a fresh random value. Generate one with:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Example connection string:

   ```text
   mysql+pymysql://USERNAME:PASSWORD@127.0.0.1:3306/student_attendance
   ```

   URL-encode special characters in the username/password. Do not commit `.env`; `.gitignore` excludes it. `SESSION_COOKIE_SECURE=0` is for local HTTP development; set it to `1` when using HTTPS.
4. Create tables, triggers, view, and sample records from the VS Code terminal:

   ```powershell
   cmd /c "mysql -u USERNAME -p < schema.sql"
   cmd /c "mysql -u USERNAME -p student_attendance < sample_data.sql"
   flask --app run.py db upgrade
   ```

   These SQL scripts are for a fresh database and sample inserts are not idempotent. Do not import the sample data a second time without recreating the database.
5. Start the server:

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000/health` and expect `{"database":"mysql","status":"ok"}`. Then visit `http://127.0.0.1:5000/`.
6. Demo accounts in `sample_data.sql` use the password `DemoPassword123!`. Change or remove these accounts before entering real data. To create another admin interactively, run `flask --app run.py create-admin`.

### Existing database upgrades

Set the correct MySQL `DATABASE_URL`, activate the virtual environment, and run:

```powershell
flask --app run.py db upgrade
```

The migration chain adds compatibility columns/constraints where missing, installs the attendance analytics view, and installs the subject-consistency and role/profile integrity triggers if absent. Older accounts without a password hash can be assigned one with `flask --app run.py set-user-password EMAIL`.

## Deploy to Render

The repository includes [`render.yaml`](render.yaml). It creates a free Python web service, installs Gunicorn, binds to Render's `$PORT`, uses `/health` as its health check, generates a session secret, and requests `DATABASE_URL` as a secret value. Render does not provide the MySQL database for this blueprint; configure the existing hosted MySQL URL in Render's environment settings and allow connections from the service.

1. Push the `main` branch to GitHub and sign in to Render with the GitHub account that can access the repository.
2. In Render, choose **New → Blueprint**, select `attendance-monitoring-system`, and apply `render.yaml`.
3. Enter the existing MySQL SQLAlchemy URL (`mysql+pymysql://...`) in the `DATABASE_URL` secret prompt. Never put this value in Git or a checked-in file. Keep the generated `FLASK_SECRET_KEY`; do not reuse the development key.
4. After the web service is created and its environment variables are set, open its Shell and run `flask --app run.py db upgrade`. This applies pending additive Alembic changes (including the latest integrity triggers). Take a database backup first even though this revision is designed to be additive.
5. Wait for the service health check to pass, then open the HTTPS `onrender.com` URL and `/health`. The health endpoint performs `SELECT 1` against MySQL, so it remains unhealthy if the database is unreachable or credentials/TLS are incorrect.

The free web service may spin down after inactivity. The existing MySQL host must permit TLS/network connections from Render; use its documented connection string and access controls. The service uses secure session cookies and requires HTTPS.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | MySQL/PyMySQL connection string | No usable connection by default |
| `FLASK_SECRET_KEY` | Session signing key; required and must be changed from the example | None |
| `FLASK_DEBUG` | Flask debug mode | `0` in `.env.example` |
| `ATTENDANCE_THRESHOLD` | Shortage/prediction target from 0 to 100 | `75` |
| `SESSION_COOKIE_SECURE` | Set secure cookie flag behind HTTPS | `0` |

## Reports

Sign in and open **Reports** in the sidebar. Select student, subject, date range, and/or search filters; choose student attendance, subject-wise, shortage, or date-wise report. **Export CSV** applies the same role and filter scope. Spreadsheet-formula-like text is escaped in CSV cells. **Print** uses a print-specific stylesheet.

Administrators can query institution records; faculty are restricted to their assigned subjects; students are restricted to their own profile. Date ranges apply to conducted sessions. A shortage flag is based on all conducted classes, even if a report displays only a date range.

## Security audit

- Management and report SQL uses fixed query catalogs and bound parameters; filters are not interpolated into SQL. Jinja autoescaping remains enabled for HTML output.
- Passwords are stored as Werkzeug hashes. Login clears the prior session, logout is POST-only, and Flask-Login plus role decorators protect routes.
- Flask-WTF CSRF protection applies to state-changing requests. Form fields validate lengths, formats, and ranges; report dates and IDs are parsed and invalid ranges return HTTP 400.
- Faculty and student report/dashboard data is constrained by authenticated IDs in SQL. CSV downloads use the same server-side scope, neutralize formula-leading cells, and send `Cache-Control: no-store`.
- Secrets and database URLs are configured through `.env`; `.env` is ignored by Git. The checked-in template disables debug mode and requires a replacement session key. Cookies are HttpOnly and SameSite=Lax; enable the Secure flag behind HTTPS.
- Production hardening such as login rate limiting, centralized audit logging, HTTPS termination, and a restrictive Content-Security-Policy has not been configured. This is a college project, not a deployment-ready service.

## Testing

Run the automated suite from the activated VS Code terminal:

```powershell
python -m pytest -q
```

The tests cover auth/authorization, management CRUD SQL and rollback behavior, attendance calculation edge cases, report filtering/export, SQL catalog compilation for MySQL, and dashboard scoping. Tests that mock database operations do not prove that the local MySQL server accepted a migration or executed a report query. To verify MySQL itself, configure working credentials, run the setup above, then test `/health`, the UI, and queries against the loaded sample data.

## Audit notes and limitations

- MySQL 8+ is required; SQLite and other dialects are intentionally rejected. Live migration/query behavior depends on an available configured MySQL service.
- This project does not currently include an attendance-entry or scheduled-session management UI; analytics/reports read records in `class_sessions` and `attendance`. Attendance rows in the sample SQL exist only to demonstrate analytics.
- Reports are not paginated; a large institutional dataset may require date filters or a future pagination/streaming change. Search uses leading-wildcard `LIKE` and is not suitable for large-scale full-text search without an appropriate index strategy.
- Chart.js is fetched from a CDN, so dashboard charts require network access. The rest of the application does not bundle the Chart.js library.
- The database has no stored procedures. Existing transactional application services and triggers address the current business rules without unnecessary procedures.
- The local MySQL integration check previously returned `ERROR 1045` for the configured root account, so live schema creation, migration, and SQL execution have not been claimed as verified.
- Deployment is configured for Render, but the live service is not active until a Render account connects the repository and supplies the MySQL secret.

## DBMS documentation

- [ER diagram](dbms_docs/ER_DIAGRAM.md)
- [Schema, constraints, and indexes](dbms_docs/SCHEMA.md)
- [Database audit findings](dbms_docs/DATABASE_AUDIT.md)
- [Table relationships](dbms_docs/RELATIONSHIPS.md)
- [1NF/2NF/3NF explanation](dbms_docs/NORMALIZATION.md)
- [Important SQL and transaction examples](dbms_docs/IMPORTANT_SQL.md)
- [Sample database contents](dbms_docs/SAMPLE_DATA.md)
