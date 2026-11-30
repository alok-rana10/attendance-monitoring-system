import csv
import io
from datetime import date
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, render_template, request
from flask_login import current_user
from sqlalchemy import text

from app.analytics import calculate_attendance_analysis
from app.auth import roles_required
from app.extensions import db
from app.sql_queries import fetch_all, fetch_one, load_queries

reports_bp = Blueprint("reports", __name__)
_REPORT_QUERY_FILE = Path(__file__).resolve().parent.parent / "sql" / "reports_queries.sql"
REPORT_QUERIES = load_queries(_REPORT_QUERY_FILE)

REPORTS = {
    "students": {
        "title": "Student attendance",
        "query": "report_student_summary",
        "columns": (
            ("student_number", "Student number"),
            ("student_name", "Student"),
            ("subject_code", "Subject"),
            ("subject_name", "Subject name"),
            ("term", "Term"),
            ("enrollment_status", "Enrollment"),
            ("total_classes", "Conducted"),
            ("attended_classes", "Attended"),
            ("missed_classes", "Missed"),
            ("excused_classes", "Excused"),
            ("attendance_percentage", "Attendance %"),
            ("is_shortage", "Below threshold"),
        ),
    },
    "subjects": {
        "title": "Subject-wise attendance",
        "query": "report_subject_summary",
        "columns": (
            ("subject_code", "Subject"),
            ("subject_name", "Subject name"),
            ("semester", "Semester"),
            ("faculty_name", "Faculty"),
            ("enrollment_count", "Enrollments"),
            ("total_classes", "Conducted records"),
            ("attended_classes", "Attended"),
            ("missed_classes", "Missed"),
            ("excused_classes", "Excused"),
            ("attendance_percentage", "Attendance %"),
            ("shortage_students", "Shortages"),
        ),
    },
    "shortages": {
        "title": "Attendance shortages",
        "query": "report_shortages",
        "columns": (
            ("student_number", "Student number"),
            ("student_name", "Student"),
            ("subject_code", "Subject"),
            ("subject_name", "Subject name"),
            ("faculty_name", "Faculty"),
            ("term", "Term"),
            ("attendance_percentage", "Attendance %"),
            ("attended_classes", "Attended"),
            ("missed_classes", "Missed"),
            ("total_classes", "Conducted"),
            ("classes_needed_consecutively", "Consecutive classes needed"),
            ("remaining_classes", "Remaining scheduled"),
            ("target_achievable", "Target achievable"),
        ),
    },
    "dates": {
        "title": "Date-wise attendance",
        "query": "report_date_summary",
        "columns": (
            ("session_date", "Date"),
            ("subject_code", "Subject"),
            ("subject_name", "Subject name"),
            ("faculty_name", "Faculty"),
            ("sessions_conducted", "Sessions"),
            ("enrolled_students", "Enrollment records"),
            ("attended_classes", "Attended"),
            ("missed_classes", "Missed"),
            ("excused_classes", "Excused"),
            ("attendance_percentage", "Attendance %"),
        ),
    },
}


def _optional_date(name):
    value = request.args.get(name, "").strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        abort(400, description=f"{name.replace('_', ' ').title()} must use YYYY-MM-DD format.")


def _optional_id(name):
    value = request.args.get(name, "").strip()
    if not value:
        return None
    try:
        identifier = int(value)
    except ValueError:
        abort(400, description=f"{name.replace('_', ' ').title()} must be a positive integer.")
    if identifier < 1:
        abort(400, description=f"{name.replace('_', ' ').title()} must be a positive integer.")
    return identifier


def _filters():
    report_type = request.args.get("report_type", "students").strip()
    if report_type not in REPORTS:
        abort(400, description="Choose a valid report type.")

    start_date = _optional_date("start_date")
    end_date = _optional_date("end_date")
    if start_date and end_date and start_date > end_date:
        abort(400, description="Start date must be on or before end date.")

    search = request.args.get("search", "").strip()
    if len(search) > 100:
        abort(400, description="Search must be 100 characters or fewer.")

    student_id = _optional_id("student_id")
    subject_id = _optional_id("subject_id")
    faculty_user_id = None
    if current_user.role == "faculty":
        faculty_user_id = current_user.user_id
    elif current_user.role == "student":
        profile = fetch_one(
            "dashboard_student_profile", {"user_id": current_user.user_id}
        )
        if profile is None:
            abort(403)
        student_id = profile["student_id"]
    return {
        "report_type": report_type,
        "search": search,
        "student_id": student_id,
        "subject_id": subject_id,
        "faculty_user_id": faculty_user_id,
        "start_date": start_date,
        "end_date": end_date,
        "threshold": current_app.config["ATTENDANCE_THRESHOLD"],
    }


def _report_rows(filters):
    report = REPORTS[filters["report_type"]]
    rows = [
        dict(row)
        for row in db.session.execute(
            text(REPORT_QUERIES[report["query"]]), filters
        ).mappings().all()
    ]
    if filters["report_type"] == "shortages":
        for row in rows:
            row.update(
                calculate_attendance_analysis(
                    attended_classes=row["attended_classes"],
                    missed_classes=row["missed_classes"],
                    total_classes=row["total_classes"],
                    excused_classes=row["excused_classes"],
                    remaining_classes=row["remaining_classes"],
                    threshold=filters["threshold"],
                )
            )
    return rows


def _report_context(filters, rows):
    choices_parameters = {
        "student_id": filters["student_id"] if current_user.role == "student" else None,
        "faculty_user_id": filters["faculty_user_id"],
    }
    students = []
    if current_user.role != "student":
        students = fetch_all("report_student_choices", choices_parameters)
    subjects = fetch_all("report_subject_choices", choices_parameters)
    return {
        "report_type": filters["report_type"],
        "report": REPORTS[filters["report_type"]],
        "reports": REPORTS,
        "rows": rows,
        "students": students,
        "subjects": subjects,
        "filters": filters,
        "threshold": filters["threshold"],
    }


@reports_bp.get("/reports")
@roles_required("admin", "faculty", "student")
def index():
    filters = _filters()
    rows = _report_rows(filters)
    return render_template("reports.html", **_report_context(filters, rows))


@reports_bp.get("/reports/export.csv")
@roles_required("admin", "faculty", "student")
def export_csv():
    filters = _filters()
    report = REPORTS[filters["report_type"]]
    rows = _report_rows(filters)
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow([label for _, label in report["columns"]])
    for row in rows:
        writer.writerow([_safe_csv_value(row.get(key)) for key, _ in report["columns"]])

    filename = f"attendance_{filters['report_type']}_{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


def _safe_csv_value(value):
    if isinstance(value, str) and value.lstrip("\ufeff \t\r\n")[:1] in {
        "=",
        "+",
        "-",
        "@",
    }:
        return "'" + value
    return value
