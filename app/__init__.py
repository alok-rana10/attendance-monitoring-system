import math
from collections import Counter
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import models
from app.analytics import get_dashboard_analytics
from app.auth import auth_bp, register_auth_cli
from app.config import Config
from app.extensions import csrf, db, login_manager, migrate
from app.management import management_bp
from app.reports import reports_bp
from app.sql_queries import fetch_one


def create_app(test_config=None):
    project_root = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        template_folder=str(project_root / "templates"),
        static_folder=str(project_root / "static"),
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY") or app.config["SECRET_KEY"] == "replace_with_a_random_secret_key":
        raise RuntimeError("Set FLASK_SECRET_KEY to a strong random value before starting the application.")

    try:
        attendance_threshold = float(app.config["ATTENDANCE_THRESHOLD"])
    except (TypeError, ValueError) as error:
        raise RuntimeError("ATTENDANCE_THRESHOLD must be a number from 0 to 100.") from error
    if not math.isfinite(attendance_threshold) or not 0 <= attendance_threshold <= 100:
        raise RuntimeError("ATTENDANCE_THRESHOLD must be a number from 0 to 100.")
    app.config["ATTENDANCE_THRESHOLD"] = attendance_threshold

    database_url = app.config.get("SQLALCHEMY_DATABASE_URI")
    if database_url and not database_url.startswith("mysql+pymysql://"):
        raise RuntimeError("DATABASE_URL must use the mysql+pymysql:// driver.")

    db.init_app(app)
    migrate.init_app(app, db, directory="migrations")
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Sign in to access that page."
    login_manager.login_message_category = "error"
    csrf.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(management_bp)
    app.register_blueprint(reports_bp)
    register_auth_cli(app)

    @app.get("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return redirect(url_for("auth.login"))

    @app.get("/dashboard")
    @login_required
    def dashboard():
        threshold = app.config["ATTENDANCE_THRESHOLD"]
        if current_user.role == "admin":
            metrics = fetch_one("dashboard_admin_metrics")
            analytics = get_dashboard_analytics(threshold)
        elif current_user.role == "faculty":
            metrics = fetch_one("dashboard_faculty_metrics", {"user_id": current_user.user_id})
            if metrics is None:
                abort(403)
            analytics = get_dashboard_analytics(
                threshold, faculty_user_id=current_user.user_id
            )
        else:
            profile = fetch_one(
                "dashboard_student_profile", {"user_id": current_user.user_id}
            )
            if profile is None:
                abort(403)
            metrics = {"profile": profile}
            analytics = get_dashboard_analytics(
                threshold, student_id=profile["student_id"]
            )
        risk_labels = ["Critical", "High", "Moderate", "Low", "Unknown"]
        risk_counts = Counter(
            row["risk_category"] for row in analytics["enrollments"]
        )
        chart_data = {
            "distributionLabels": [
                row["attendance_band"] for row in analytics["distribution"]
            ],
            "distributionValues": [
                row["enrollment_count"] for row in analytics["distribution"]
            ],
            "subjectLabels": [
                row["subject_code"] for row in analytics["subjects"]
            ],
            "subjectValues": [
                row["attendance_percentage"] for row in analytics["subjects"]
            ],
            "riskLabels": risk_labels,
            "riskValues": [
                risk_counts[label.lower()] for label in risk_labels
            ],
            "trendLabels": [
                row["session_date"].isoformat()
                if hasattr(row["session_date"], "isoformat")
                else str(row["session_date"])
                for row in analytics["trend"]
            ],
            "trendValues": [
                row["attendance_percentage"] for row in analytics["trend"]
            ],
        }
        return render_template(
            "dashboard.html",
            metrics=metrics,
            analytics=analytics,
            chart_data=chart_data,
            role=current_user.role,
        )

    @app.get("/health")
    def health():
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok", database="mysql")

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error):
        db.session.rollback()
        return (
            render_template(
                "integrity_error.html",
                message="The database rejected this change because it conflicts with a unique value or related record.",
            ),
            409,
        )

    return app
