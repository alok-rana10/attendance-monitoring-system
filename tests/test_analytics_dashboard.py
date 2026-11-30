from unittest.mock import patch

from werkzeug.security import generate_password_hash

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

ANALYTICS = {
    "threshold": 75.0,
    "summary": {
        "active_enrollments": 1,
        "enrollments_with_data": 1,
        "enrollments_without_data": 0,
        "shortage_count": 1,
        "total_attended": 1,
        "total_missed": 3,
        "average_attendance": 25.0,
    },
    "enrollments": [],
    "shortages": [],
    "subjects": [],
    "distribution": [
        {"attendance_band": "Below threshold", "enrollment_count": 1}
    ],
    "trend": [],
    "students": [],
    "faculty_statistics": [],
}


def _client_for_user(app, user):
    client = app.test_client()
    login_row = {**ADMIN, "user_id": user.user_id, "role": user.role}
    with patch("app.auth.fetch_one", return_value=login_row):
        response = client.post(
            "/login",
            data={"email": login_row["email"], "password": "GoodPassword123!"},
        )
    assert response.status_code == 302
    return client


def test_admin_dashboard_uses_mysql_metrics_and_renders_analytics():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
        }
    )
    user = User(
        user_id=1,
        full_name="A College Admin",
        email="admin@example.edu",
        role="admin",
        is_active=True,
    )
    client = _client_for_user(app, user)
    with patch.object(login_manager, "_user_callback", return_value=user), patch(
        "app.fetch_one",
        return_value={"students": 10, "faculty": 3, "subjects": 7},
    ), patch("app.get_dashboard_analytics", return_value=ANALYTICS) as analytics:
        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Attendance distribution" in response.data
    assert b"Shortage risk distribution" in response.data
    assert b"Subject analytics" in response.data
    assert b"10" in response.data
    analytics.assert_called_once_with(75.0)


def test_student_dashboard_scopes_analytics_to_own_profile():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
        }
    )
    user = User(
        user_id=3,
        full_name="A Student",
        email="student@example.edu",
        role="student",
        is_active=True,
    )
    client = _client_for_user(app, user)
    with patch.object(login_manager, "_user_callback", return_value=user), patch(
        "app.fetch_one",
        return_value={
            "student_id": 42,
            "full_name": "A Student",
            "student_number": "S-42",
            "program": "Computer Science",
            "academic_year": 2,
        },
    ), patch("app.get_dashboard_analytics", return_value=ANALYTICS) as analytics:
        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"My subject attendance" in response.data
    analytics.assert_called_once_with(75.0, student_id=42)


def test_faculty_dashboard_scopes_analytics_to_assigned_faculty():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production",
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://test:unused@127.0.0.1:3306/student_attendance"
            ),
        }
    )
    user = User(
        user_id=2,
        full_name="A Faculty",
        email="faculty@example.edu",
        role="faculty",
        is_active=True,
    )
    client = _client_for_user(app, user)
    with patch.object(login_manager, "_user_callback", return_value=user), patch(
        "app.fetch_one",
        return_value={"faculty_id": 8, "subjects": 2, "active_students": 10},
    ), patch("app.get_dashboard_analytics", return_value=ANALYTICS) as analytics:
        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Student attendance" in response.data
    analytics.assert_called_once_with(75.0, faculty_user_id=2)
