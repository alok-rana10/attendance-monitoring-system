"""Add account password hashes and subject semester.

Revision ID: 20261130_auth_management
Revises:
Create Date: 2026-11-30
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "20261130_auth_management"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "password_hash" not in user_columns:
        op.add_column(
            "users",
            sa.Column("password_hash", sa.String(length=255), nullable=True),
        )

    subject_columns = {column["name"] for column in inspector.get_columns("subjects")}
    if "semester" not in subject_columns:
        op.add_column(
            "subjects",
            sa.Column(
                "semester",
                mysql.TINYINT(unsigned=True),
                nullable=False,
                server_default=sa.text("1"),
            ),
        )
        op.alter_column(
            "subjects",
            "semester",
            existing_type=mysql.TINYINT(unsigned=True),
            server_default=None,
        )

    check_names = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints("subjects")
    }
    if "ck_subjects_semester" not in check_names:
        op.create_check_constraint(
            "ck_subjects_semester",
            "subjects",
            "semester BETWEEN 1 AND 8",
        )

    attendance_foreign_keys = {
        constraint.get("name"): constraint
        for constraint in inspector.get_foreign_keys("attendance")
    }
    enrollment_fk = attendance_foreign_keys.get("fk_attendance_enrollment")
    if enrollment_fk and (enrollment_fk.get("options") or {}).get("ondelete", "").upper() != "RESTRICT":
        op.drop_constraint("fk_attendance_enrollment", "attendance", type_="foreignkey")
        op.create_foreign_key(
            "fk_attendance_enrollment",
            "attendance",
            "enrollments",
            ["enrollment_id"],
            ["enrollment_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
        )


def downgrade():
    inspector = sa.inspect(op.get_bind())
    check_names = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints("subjects")
    }
    if "ck_subjects_semester" in check_names:
        op.drop_constraint("ck_subjects_semester", "subjects", type_="check")

    attendance_foreign_keys = {
        constraint.get("name"): constraint
        for constraint in inspector.get_foreign_keys("attendance")
    }
    enrollment_fk = attendance_foreign_keys.get("fk_attendance_enrollment")
    if enrollment_fk and (enrollment_fk.get("options") or {}).get("ondelete", "").upper() != "CASCADE":
        op.drop_constraint("fk_attendance_enrollment", "attendance", type_="foreignkey")
        op.create_foreign_key(
            "fk_attendance_enrollment",
            "attendance",
            "enrollments",
            ["enrollment_id"],
            ["enrollment_id"],
            onupdate="CASCADE",
            ondelete="CASCADE",
        )

    subject_columns = {column["name"] for column in inspector.get_columns("subjects")}
    if "semester" in subject_columns:
        op.drop_column("subjects", "semester")

    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "password_hash" in user_columns:
        op.drop_column("users", "password_hash")
