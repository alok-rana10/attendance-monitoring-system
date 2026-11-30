"""Enforce cross-table database integrity.

Revision ID: 20261130_database_integrity
Revises: 20261130_attendance_analytics
Create Date: 2026-11-30
"""

from alembic import op

revision = "20261130_database_integrity"
down_revision = "20261130_attendance_analytics"
branch_labels = None
depends_on = None


_TRIGGERS = {
    "trg_attendance_subject_match_insert": """
        CREATE TRIGGER trg_attendance_subject_match_insert
        BEFORE INSERT ON attendance
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM enrollments AS e
                JOIN class_sessions AS cs ON cs.subject_id = e.subject_id
                WHERE e.enrollment_id = NEW.enrollment_id
                  AND cs.session_id = NEW.session_id
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Attendance enrollment and session must belong to the same subject';
            END IF;
        END
    """,
    "trg_attendance_subject_match_update": """
        CREATE TRIGGER trg_attendance_subject_match_update
        BEFORE UPDATE ON attendance
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM enrollments AS e
                JOIN class_sessions AS cs ON cs.subject_id = e.subject_id
                WHERE e.enrollment_id = NEW.enrollment_id
                  AND cs.session_id = NEW.session_id
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Attendance enrollment and session must belong to the same subject';
            END IF;
        END
    """,
    "trg_enrollment_subject_match_update": """
        CREATE TRIGGER trg_enrollment_subject_match_update
        BEFORE UPDATE ON enrollments
        FOR EACH ROW
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM attendance AS a
                JOIN class_sessions AS cs ON cs.session_id = a.session_id
                WHERE a.enrollment_id = NEW.enrollment_id
                  AND cs.subject_id <> NEW.subject_id
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Enrollment subject cannot conflict with existing attendance sessions';
            END IF;
        END
    """,
    "trg_class_session_subject_match_update": """
        CREATE TRIGGER trg_class_session_subject_match_update
        BEFORE UPDATE ON class_sessions
        FOR EACH ROW
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM attendance AS a
                JOIN enrollments AS e ON e.enrollment_id = a.enrollment_id
                WHERE a.session_id = NEW.session_id
                  AND e.subject_id <> NEW.subject_id
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Class session subject cannot conflict with existing attendance enrollments';
            END IF;
        END
    """,
    "trg_students_role_insert": """
        CREATE TRIGGER trg_students_role_insert
        BEFORE INSERT ON students
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM users
                WHERE user_id = NEW.user_id AND role = 'student'
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Student profile must reference a student account';
            END IF;
        END
    """,
    "trg_students_role_update": """
        CREATE TRIGGER trg_students_role_update
        BEFORE UPDATE ON students
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM users
                WHERE user_id = NEW.user_id AND role = 'student'
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Student profile must reference a student account';
            END IF;
        END
    """,
    "trg_faculty_role_insert": """
        CREATE TRIGGER trg_faculty_role_insert
        BEFORE INSERT ON faculty
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM users
                WHERE user_id = NEW.user_id AND role = 'faculty'
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Faculty profile must reference a faculty account';
            END IF;
        END
    """,
    "trg_faculty_role_update": """
        CREATE TRIGGER trg_faculty_role_update
        BEFORE UPDATE ON faculty
        FOR EACH ROW
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM users
                WHERE user_id = NEW.user_id AND role = 'faculty'
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Faculty profile must reference a faculty account';
            END IF;
        END
    """,
    "trg_users_role_profile_update": """
        CREATE TRIGGER trg_users_role_profile_update
        BEFORE UPDATE ON users
        FOR EACH ROW
        BEGIN
            IF NEW.role <> OLD.role AND (
                (NEW.role <> 'student' AND EXISTS (
                    SELECT 1 FROM students WHERE user_id = OLD.user_id
                ))
                OR
                (NEW.role <> 'faculty' AND EXISTS (
                    SELECT 1 FROM faculty WHERE user_id = OLD.user_id
                ))
            ) THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Account role cannot conflict with its existing profile';
            END IF;
        END
    """,
}


def upgrade():
    existing = {
        row[0]
        for row in op.get_bind().exec_driver_sql(
            "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS "
            "WHERE TRIGGER_SCHEMA = DATABASE()"
        )
    }
    for name, statement in _TRIGGERS.items():
        if name not in existing:
            op.execute(statement)


def downgrade():
    for name in reversed(tuple(_TRIGGERS)):
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
