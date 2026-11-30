from unittest.mock import patch

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import mysql
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import login_manager
from app.models import User
from app.reports import REPORT_QUERIES, _safe_csv_value

ADMIN_ROW = {
    "user_id": 1,
    "full_name": "A College Admin",
    "email": "admin@example.edu",
    "password_hash": generate_password_hash("GoodPassword123!"),
    "role": "admin",
    "is_active": 1,
}


@pytest.fixture
def app():
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
            "WTF_CSRF_ENABLED": False,
        }
    )


def _client_for_user(app, user):
    client = app.test_client()
    login_row = {**ADMIN_ROW, "user_id": user.user_id, "role": user.role}
    with patch("app.auth.fetch_one", return_value=login_row):
        response = client.post(
            "/login",
            data={"email": login_row["email"], "password": "GoodPassword123!"},
        )
    assert response.status_code == 302
    return client


class _FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def all(self):
        return self.rows


def test_report_queries_compile_for_mysql_and_have_scoped_parameters():
    assert set(REPORT_QUERIES) >= {
        "report_student_summary",
        "report_subject_summary",
        "report_shortages",
        "report_date_summary",
    }
    for query in REPORT_QUERIES.values():
        text(query).compile(dialect=mysql.dialect())
    for name in (
        "report_student_summary",
        "report_subject_summary",
        "report_shortages",
        "report_date_summary",
    ):
        query = REPORT_QUERIES[name]
        assert ":student_id" in query
        assert ":faculty_user_id" in query
        assert ":start_date" in query
        assert ":end_date" in query


def test_reports_require_authentication(app):
    client = app.test_client()
    for path in ("/reports", "/reports/export.csv"):
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_admin_report_renders_filters_and_csv_export_uses_same_scope(app):
    admin = User(
        user_id=1,
        full_name=ADMIN_ROW["full_name"],
        email=ADMIN_ROW["email"],
        role="admin",
        is_active=True,
    )
    client = _client_for_user(app, admin)
    row = {
        "student_number": "STU-1",
        "student_name": "Taylor Student",
        "subject_code": "DBMS201",
        "subject_name": "Databases",
        "term": "2026-Fall",
        "enrollment_status": "active",
        "total_classes": 4,
        "attended_classes": 3,
        "missed_classes": 1,
        "excused_classes": 0,
        "attendance_percentage": 75.0,
        "is_shortage": False,
    }
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.reports.fetch_all", return_value=[]
    ), patch(
        "app.reports.db.session.execute", return_value=_FakeResult([row])
    ) as execute:
        response = client.get(
            "/reports?report_type=students&start_date=2026-09-01&search=Taylor"
        )
        assert response.status_code == 200
        assert b"Taylor Student" in response.data
        assert b"Student attendance" in response.data

        csv_response = client.get(
            "/reports/export.csv?report_type=students&start_date=2026-09-01&search=Taylor"
        )
    assert csv_response.status_code == 200
    assert csv_response.mimetype == "text/csv"
    assert csv_response.headers["Cache-Control"] == "no-store"
    assert b"Student number,Student,Subject" in csv_response.data
    assert b"Taylor Student" in csv_response.data
    parameters = execute.call_args.args[1]
    assert parameters["start_date"].isoformat() == "2026-09-01"
    assert parameters["faculty_user_id"] is None


def test_student_report_is_scoped_to_logged_in_profile(app):
    student = User(
        user_id=8,
        full_name="Taylor Student",
        email="student@example.edu",
        role="student",
        is_active=True,
    )
    client = _client_for_user(app, student)
    with patch.object(login_manager, "_user_callback", return_value=student), patch(
        "app.reports.fetch_one",
        return_value={"student_id": 42, "full_name": student.full_name},
    ), patch(
        "app.reports.fetch_all", return_value=[]
    ), patch(
        "app.reports.db.session.execute", return_value=_FakeResult([])
    ) as execute:
        response = client.get("/reports?report_type=shortages&student_id=999")
    assert response.status_code == 200
    assert b"All students" not in response.data
    assert execute.call_args.args[1]["student_id"] == 42


def test_faculty_report_is_scoped_to_assigned_faculty(app):
    faculty = User(
        user_id=6,
        full_name="Morgan Faculty",
        email="faculty@example.edu",
        role="faculty",
        is_active=True,
    )
    client = _client_for_user(app, faculty)
    with patch.object(login_manager, "_user_callback", return_value=faculty), patch(
        "app.reports.fetch_all", return_value=[]
    ), patch(
        "app.reports.db.session.execute", return_value=_FakeResult([])
    ) as execute:
        response = client.get("/reports?report_type=subjects&student_id=42")
    assert response.status_code == 200
    parameters = execute.call_args.args[1]
    assert parameters["faculty_user_id"] == faculty.user_id
    assert parameters["student_id"] == 42


def test_report_rejects_invalid_date_range_before_query(app):
    admin = User(
        user_id=1,
        full_name=ADMIN_ROW["full_name"],
        email=ADMIN_ROW["email"],
        role="admin",
        is_active=True,
    )
    client = _client_for_user(app, admin)
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.reports.db.session.execute"
    ) as execute:
        response = client.get(
            "/reports?start_date=2026-12-01&end_date=2026-11-01"
        )
    assert response.status_code == 400
    execute.assert_not_called()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=1+1", "'=1+1"),
        ("  @SUM(A1:A2)", "'  @SUM(A1:A2)"),
        ("\ufeff=1+1", "'\ufeff=1+1"),
        ("ordinary text", "ordinary text"),
        (42, 42),
        (None, None),
    ],
)
def test_csv_formula_cells_are_neutralized(value, expected):
    assert _safe_csv_value(value) == expected


def test_database_schema_has_profile_role_guards():
    from pathlib import Path

    schema = (
        Path(__file__).resolve().parents[1] / "schema.sql"
    ).read_text(encoding="utf-8")
    for trigger in (
        "trg_students_role_insert",
        "trg_students_role_update",
        "trg_faculty_role_insert",
        "trg_faculty_role_update",
        "trg_users_role_profile_update",
    ):
        assert f"CREATE TRIGGER {trigger}" in schema


def test_database_integrity_migration_follows_analytics_migration():
    from pathlib import Path
    import importlib.util

    migration_file = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "20261130_database_integrity.py"
    )
    spec = importlib.util.spec_from_file_location("role_profile_migration", migration_file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.revision == "20261130_database_integrity"
    assert migration.down_revision == "20261130_attendance_analytics"
    assert len(migration._TRIGGERS) == 9
    assert set(migration._TRIGGERS).issubset(
        {
            "trg_attendance_subject_match_insert",
            "trg_attendance_subject_match_update",
            "trg_enrollment_subject_match_update",
            "trg_class_session_subject_match_update",
            "trg_students_role_insert",
            "trg_students_role_update",
            "trg_faculty_role_insert",
            "trg_faculty_role_update",
            "trg_users_role_profile_update",
        }
    )
