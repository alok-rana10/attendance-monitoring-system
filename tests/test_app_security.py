from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from app import create_app
from app.extensions import login_manager
from app.models import User

ADMIN = {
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


def sign_in(client, user=ADMIN):
    with patch("app.auth.fetch_one", return_value=user):
        response = client.post(
            "/login",
            data={"email": user["email"], "password": "GoodPassword123!"},
        )
    assert response.status_code == 302
    return response


def test_login_uses_password_hash_and_rejects_external_next(app):
    client = app.test_client()
    sign_in(client)
    with client.session_transaction() as session:
        assert session["_user_id"] == "1"

    client = app.test_client()
    with patch("app.auth.fetch_one", return_value=ADMIN):
        response = client.post(
            "/login?next=https://outside.example/",
            data={"email": ADMIN["email"], "password": "wrong-password"},
        )
    assert response.status_code == 200
    with client.session_transaction() as session:
        assert "_user_id" not in session

    with patch("app.auth.fetch_one", return_value=ADMIN):
        response = client.post(
            "/login?next=https://outside.example/",
            data={"email": ADMIN["email"], "password": "GoodPassword123!"},
        )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    assert check_password_hash(ADMIN["password_hash"], "GoodPassword123!")


def test_authentication_redirect_and_role_denial(app):
    client = app.test_client()
    response = client.get("/students")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    student = User(
        user_id=3,
        full_name="Student User",
        email="student@example.edu",
        role="student",
        is_active=True,
    )
    sign_in(client, {**ADMIN, "user_id": 3, "role": "student"})
    with patch.object(login_manager, "_user_callback", return_value=student):
        response = client.get("/students")
    assert response.status_code == 403


def test_student_create_writes_hashed_account_and_profile(app):
    client = app.test_client()
    sign_in(client)
    with patch.object(
        login_manager, "_user_callback", return_value=User(**{
            "user_id": 1,
            "full_name": ADMIN["full_name"],
            "email": ADMIN["email"],
            "role": "admin",
            "is_active": True,
        })
    ), patch("app.management.execute") as execute, patch(
        "app.management.db.session.commit"
    ):
        execute.return_value.lastrowid = 15
        response = client.post(
            "/students/new",
            data={
                "full_name": "Taylor Student",
                "email": "TAYLOR@EXAMPLE.EDU",
                "password": "StudentPass123!",
                "student_number": "STU-15",
                "program": "Computer Science",
                "academic_year": "2",
            },
        )
    assert response.status_code == 302
    assert [call.args[0] for call in execute.call_args_list] == [
        "student_insert_user",
        "student_insert_profile",
    ]
    account_params = execute.call_args_list[0].args[1]
    assert account_params["email"] == "taylor@example.edu"
    assert check_password_hash(account_params["password_hash"], "StudentPass123!")
    assert execute.call_args_list[1].args[1]["user_id"] == 15


def test_student_create_rolls_back_both_writes_when_profile_insert_fails(app):
    from sqlalchemy.exc import IntegrityError

    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.execute",
        side_effect=[
            type("InsertResult", (), {"lastrowid": 15})(),
            IntegrityError("duplicate student number", {}, Exception("unique key")),
        ],
    ) as execute, patch("app.management.db.session.rollback") as rollback:
        response = client.post(
            "/students/new",
            data={
                "full_name": "Taylor Student",
                "email": "taylor@example.edu",
                "password": "StudentPass123!",
                "student_number": "STU-15",
                "program": "Computer Science",
                "academic_year": "2",
            },
        )
    assert response.status_code == 200
    assert execute.call_count == 2
    rollback.assert_called_once()


def test_csrf_is_required_when_enabled(app):
    app.config["WTF_CSRF_ENABLED"] = True
    response = app.test_client().post(
        "/login",
        data={"email": "admin@example.edu", "password": "GoodPassword123!"},
    )
    assert response.status_code == 400


def test_management_forms_render_with_data_choices(app):
    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )
    details = {
        "student_detail": {
            "student_id": 4,
            "user_id": 9,
            "full_name": "A Student",
            "email": "student@example.edu",
            "student_number": "S-4",
            "program": "Computing",
            "academic_year": 1,
        },
        "faculty_detail": {
            "faculty_id": 4,
            "user_id": 10,
            "full_name": "A Faculty",
            "email": "faculty@example.edu",
            "employee_number": "F-4",
            "department": "Computing",
        },
        "subject_detail": {
            "subject_id": 4,
            "subject_code": "DBMS401",
            "name": "Databases",
            "credits": 4.0,
            "semester": 4,
            "faculty_id": 7,
        },
    }

    def detail_for(query, _parameters=None):
        return details.get(query)

    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.fetch_all", return_value=[]
    ), patch(
        "app.management.fetch_one",
        side_effect=detail_for,
    ):
        for path in (
            "/students",
            "/students/new",
            "/students/4/edit",
            "/faculty",
            "/faculty/new",
            "/faculty/4/edit",
            "/subjects",
            "/subjects/new",
            "/subjects/4/edit",
            "/enrollments",
        ):
            response = client.get(path)
            assert response.status_code == 200, (path, response.data[:200])


def test_subject_insert_uses_selected_faculty_and_bound_values(app):
    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.fetch_all",
        return_value=[{"faculty_id": 7, "full_name": "Morgan Faculty", "employee_number": "F7"}],
    ), patch("app.management.execute") as execute, patch(
        "app.management.db.session.commit"
    ):
        response = client.post(
            "/subjects/new",
            data={
                "subject_code": "dbms301",
                "name": "Database Systems",
                "credits": "4.0",
                "semester": "3",
                "faculty_id": "7",
            },
        )
    assert response.status_code == 302
    assert execute.call_args.args[0] == "subject_insert"
    assert execute.call_args.args[1] == {
        "subject_code": "DBMS301",
        "name": "Database Systems",
        "credits": 4.0,
        "semester": 3,
        "faculty_id": 7,
    }


def test_student_delete_is_restricted_by_enrollment_history(app):
    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.fetch_one",
        side_effect=[
            {"student_id": 4, "user_id": 9},
            {"total": 1},
        ],
    ), patch("app.management.execute") as execute:
        response = client.post("/students/4/delete")
    assert response.status_code == 302
    execute.assert_not_called()


def test_student_update_changes_account_and_profile_in_sql(app):
    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )
    existing = {
        "student_id": 4,
        "user_id": 9,
        "full_name": "A Student",
        "email": "student@example.edu",
        "student_number": "S-4",
        "program": "Computing",
        "academic_year": 1,
    }
    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.fetch_one", return_value=existing
    ), patch("app.management.execute") as execute, patch(
        "app.management.db.session.commit"
    ):
        response = client.post(
            "/students/4/edit",
            data={
                "full_name": "Updated Student",
                "email": "UPDATED@example.edu",
                "password": "",
                "student_number": "S-4B",
                "program": "Information Systems",
                "academic_year": "2",
            },
        )
    assert response.status_code == 302
    assert [call.args[0] for call in execute.call_args_list] == [
        "student_update_user",
        "student_update_profile",
    ]
    assert execute.call_args_list[0].args[1]["password_hash"] is None
    assert execute.call_args_list[1].args[1]["student_number"] == "S-4B"


def test_enrollment_insert_uses_database_uniqueness_guard(app):
    from sqlalchemy.exc import IntegrityError

    client = app.test_client()
    sign_in(client)
    admin = User(
        user_id=1,
        full_name=ADMIN["full_name"],
        email=ADMIN["email"],
        role="admin",
        is_active=True,
    )

    def choices_for(query, _parameters=None):
        if query == "student_choices":
            return [{"student_id": 3, "full_name": "A Student"}]
        if query == "subject_choices":
            return [{"subject_id": 8, "subject_code": "DBMS301", "name": "Databases", "semester": 3}]
        return []

    with patch.object(login_manager, "_user_callback", return_value=admin), patch(
        "app.management.fetch_all", side_effect=choices_for
    ), patch(
        "app.management.execute",
        side_effect=IntegrityError("duplicate enrollment", {}, Exception("unique key")),
    ) as execute, patch("app.management.db.session.rollback"):
        response = client.post(
            "/enrollments",
            data={"student_id": "3", "subject_id": "8", "term": "2026-Fall"},
        )
    assert response.status_code == 200
    assert execute.call_args.args[0] == "enrollment_insert"
    assert b"already exists" in response.data
