from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, text
from sqlalchemy.dialects import mysql

from app import create_app
from app.extensions import db
from app.sql_queries import QUERIES


def test_management_query_catalog_covers_required_sql_operations():
    source = "\n".join(QUERIES.values()).upper()
    required = (
        "INSERT",
        "UPDATE",
        "DELETE",
        "SELECT",
        "WHERE",
        "ORDER BY",
        "LIKE",
        "COUNT",
        "DISTINCT",
        "INNER JOIN",
        "LEFT JOIN",
    )
    assert len(QUERIES) >= 30
    assert all(operation in source for operation in required)


def test_user_supplied_filters_use_bound_parameters():
    assert ":search" in QUERIES["student_list"]
    assert ":search" in QUERIES["subject_list"]
    assert ":search" in QUERIES["enrollment_list"]
    assert ":student_id" in QUERIES["student_detail"]


def test_query_catalog_compiles_for_mysql_and_schema_constraints_match():
    for query in QUERIES.values():
        text(query).compile(dialect=mysql.dialect())

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
        }
    )
    with app.app_context():
        assert len(db.metadata.tables) == 7
        enrollment_constraints = db.metadata.tables["enrollments"].constraints
        assert any(
            isinstance(constraint, UniqueConstraint)
            and set(constraint.columns.keys()) == {"student_id", "subject_id", "term"}
            for constraint in enrollment_constraints
        )
        attendance_foreign_keys = [
            constraint
            for constraint in db.metadata.tables["attendance"].constraints
            if isinstance(constraint, ForeignKeyConstraint)
        ]
        enrollment_fk = next(
            constraint
            for constraint in attendance_foreign_keys
            if "enrollments.enrollment_id" in {element.target_fullname for element in constraint.elements}
        )
        assert enrollment_fk.ondelete == "RESTRICT"
