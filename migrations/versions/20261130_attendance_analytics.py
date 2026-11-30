"""Add the live attendance analytics view.

Revision ID: 20261130_attendance_analytics
Revises: 20261130_auth_management
Create Date: 2026-11-30
"""

from pathlib import Path
import re

from alembic import op

revision = "20261130_attendance_analytics"
down_revision = "20261130_auth_management"
branch_labels = None
depends_on = None


def _attendance_view_sql():
    project_root = Path(__file__).resolve().parents[2]
    query_file = project_root / "sql" / "analytics_queries.sql"
    source = query_file.read_text(encoding="utf-8")
    match = re.search(
        r"(?ms)^-- view: v_student_subject_attendance\s*\r?\n(.*?)(?=^-- query: |\Z)",
        source,
    )
    if match is None:
        raise RuntimeError(f"Attendance analytics view was not found in {query_file}.")
    return match.group(1).strip().rstrip(";")


def upgrade():
    op.execute(_attendance_view_sql())


def downgrade():
    op.execute("DROP VIEW IF EXISTS v_student_subject_attendance")
