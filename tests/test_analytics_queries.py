import importlib.util
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.dialects import mysql

from app.analytics import ANALYTICS_QUERIES, get_dashboard_analytics


def test_analytics_queries_compile_with_mysql_dialect():
    assert len(ANALYTICS_QUERIES) >= 8
    for query in ANALYTICS_QUERIES.values():
        text(query).compile(dialect=mysql.dialect())


def test_analytics_queries_demonstrate_required_dbms_features():
    query_text = "\n".join(ANALYTICS_QUERIES.values()).upper()
    assert "GROUP BY" in query_text
    assert "HAVING" in query_text
    assert "COUNT(" in query_text
    assert "SUM(" in query_text
    assert "INNER JOIN" in query_text
    assert "LEFT JOIN" in query_text
    assert "SELECT COUNT(*)" in query_text
    assert "CASE" in query_text


def test_view_definition_handles_unmarked_and_excused_sessions():
    project_root = Path(__file__).resolve().parents[1]
    query_file = project_root / "sql" / "analytics_queries.sql"
    view_source = query_file.read_text(encoding="utf-8").split("-- query:", 1)[0]
    assert "CREATE OR REPLACE VIEW v_student_subject_attendance" in view_source
    assert "a.attendance_id IS NULL" in view_source
    assert "a.status <> 'excused'" in view_source
    assert "CURRENT_DATE" in view_source

    migration_file = (
        project_root
        / "migrations"
        / "versions"
        / "20261130_attendance_analytics.py"
    )
    spec = importlib.util.spec_from_file_location("attendance_analytics_migration", migration_file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    migration_view = migration._attendance_view_sql()
    assert migration_view.startswith("CREATE OR REPLACE VIEW v_student_subject_attendance")
    text(migration_view).compile(dialect=mysql.dialect())


def test_dashboard_analytics_runs_mysql_queries_and_builds_scenarios(monkeypatch):
    from app import create_app

    dashboard_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
        }
    )
    rows = {
        "analytics_shortage_summary": [{
            "active_enrollments": 1,
            "enrollments_with_data": 1,
            "enrollments_without_data": 0,
            "shortage_count": 1,
            "total_attended": 1,
            "total_missed": 3,
            "average_attendance": 25,
        }],
        "analytics_enrollment_rows": [{
            "attended_classes": 1,
            "missed_classes": 3,
            "total_classes": 4,
            "excused_classes": 0,
            "remaining_classes": 4,
        }],
        "analytics_subject_summary": [],
        "analytics_shortage_list": [],
        "analytics_attendance_trend": [],
        "analytics_attendance_distribution": [],
    }

    def fake_execute(statement, _parameters):
        name = next(
            name for name, query in ANALYTICS_QUERIES.items()
            if query == statement.text
        )
        return rows.get(name, [])

    class FakeResult:
        def __init__(self, result_rows):
            self.result_rows = result_rows

        def mappings(self):
            return self

        def all(self):
            return self.result_rows

    with dashboard_app.app_context():
        monkeypatch.setattr(
            "app.analytics.db.session.execute",
            lambda statement, parameters: FakeResult(
                fake_execute(statement, parameters)
            ),
        )
        result = get_dashboard_analytics(75)
    assert result["summary"]["shortage_count"] == 1
    assert result["enrollments"][0]["attendance_percentage"] == 25
    assert result["enrollments"][0]["classes_needed_consecutively"] == 8
    assert result["enrollments"][0]["required_future_attendance"] == 5
    assert result["enrollments"][0]["target_achievable"] is False
    assert result["enrollments"][0]["predicted_scenarios"]["attend_all"] == 62.5
