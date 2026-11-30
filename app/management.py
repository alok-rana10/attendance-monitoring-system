from decimal import Decimal

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app.auth import roles_required
from app.extensions import db
from app.forms import EnrollmentForm, FacultyForm, StudentForm, SubjectForm
from app.sql_queries import execute, fetch_all, fetch_one

management_bp = Blueprint("management", __name__)


def _finish_write(success_message, error_message, endpoint, **values):
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash(error_message, "error")
        return False
    flash(success_message, "success")
    return redirect(url_for(endpoint, **values))


def _password_hash(form):
    return generate_password_hash(form.password.data) if form.password.data else None


def _load_student(student_id):
    student = fetch_one("student_detail", {"student_id": student_id})
    if student is None:
        abort(404)
    return student


def _load_faculty(faculty_id):
    faculty = fetch_one("faculty_detail", {"faculty_id": faculty_id})
    if faculty is None:
        abort(404)
    return faculty


def _load_subject(subject_id):
    subject = fetch_one("subject_detail", {"subject_id": subject_id})
    if subject is None:
        abort(404)
    return subject


@management_bp.route("/students")
@roles_required("admin")
def students():
    search = request.args.get("search", "").strip()[:100]
    return render_template(
        "students.html",
        students=fetch_all("student_list", {"search": search}),
        search=search,
    )


@management_bp.route("/students/new", methods=["GET", "POST"])
@roles_required("admin")
def student_create():
    form = StudentForm()
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors.append("An initial password is required.")
        else:
            try:
                user_result = execute(
                    "student_insert_user",
                    {
                        "full_name": form.full_name.data.strip(),
                        "email": form.email.data.strip().lower(),
                        "password_hash": generate_password_hash(form.password.data),
                    },
                )
                execute(
                    "student_insert_profile",
                    {
                        "user_id": user_result.lastrowid,
                        "student_number": form.student_number.data.strip(),
                        "program": form.program.data.strip(),
                        "academic_year": form.academic_year.data,
                    },
                )
                response = _finish_write(
                    "Student created.",
                    "Email or student number is already in use.",
                    "management.students",
                )
                if response:
                    return response
            except IntegrityError:
                db.session.rollback()
                flash("Email or student number is already in use.", "error")
    return render_template("person_form.html", form=form, kind="student", editing=False)


@management_bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def student_edit(student_id):
    student = _load_student(student_id)
    form = StudentForm(obj=None)
    if request.method == "GET":
        form.full_name.data = student["full_name"]
        form.email.data = student["email"]
        form.student_number.data = student["student_number"]
        form.program.data = student["program"]
        form.academic_year.data = student["academic_year"]
    if form.validate_on_submit():
        execute(
            "student_update_user",
            {
                "user_id": student["user_id"],
                "full_name": form.full_name.data.strip(),
                "email": form.email.data.strip().lower(),
                "password_hash": _password_hash(form),
            },
        )
        execute(
            "student_update_profile",
            {
                "student_id": student_id,
                "student_number": form.student_number.data.strip(),
                "program": form.program.data.strip(),
                "academic_year": form.academic_year.data,
            },
        )
        response = _finish_write(
            "Student updated.",
            "Email or student number is already in use.",
            "management.students",
        )
        if response:
            return response
    return render_template("person_form.html", form=form, kind="student", editing=True)


@management_bp.post("/students/<int:student_id>/delete")
@roles_required("admin")
def student_delete(student_id):
    student = _load_student(student_id)
    enrollment_count = fetch_one(
        "student_enrollment_count", {"student_id": student_id}
    )["total"]
    if enrollment_count:
        flash("This student has enrollment history and cannot be deleted.", "error")
        return redirect(url_for("management.students"))
    execute("student_delete_profile", {"student_id": student_id})
    execute("user_delete", {"user_id": student["user_id"]})
    response = _finish_write(
        "Student deleted.",
        "The student is still referenced by another record and cannot be deleted.",
        "management.students",
    )
    return response or redirect(url_for("management.students"))


@management_bp.route("/faculty")
@roles_required("admin")
def faculty():
    search = request.args.get("search", "").strip()[:100]
    return render_template(
        "faculty.html",
        faculty=fetch_all("faculty_list", {"search": search}),
        search=search,
    )


@management_bp.route("/faculty/new", methods=["GET", "POST"])
@roles_required("admin")
def faculty_create():
    form = FacultyForm()
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors.append("An initial password is required.")
        else:
            try:
                user_result = execute(
                    "faculty_insert_user",
                    {
                        "full_name": form.full_name.data.strip(),
                        "email": form.email.data.strip().lower(),
                        "password_hash": generate_password_hash(form.password.data),
                    },
                )
                execute(
                    "faculty_insert_profile",
                    {
                        "user_id": user_result.lastrowid,
                        "employee_number": form.employee_number.data.strip(),
                        "department": form.department.data.strip(),
                    },
                )
                response = _finish_write(
                    "Faculty member created.",
                    "Email or employee number is already in use.",
                    "management.faculty",
                )
                if response:
                    return response
            except IntegrityError:
                db.session.rollback()
                flash("Email or employee number is already in use.", "error")
    return render_template("person_form.html", form=form, kind="faculty", editing=False)


@management_bp.route("/faculty/<int:faculty_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def faculty_edit(faculty_id):
    member = _load_faculty(faculty_id)
    form = FacultyForm()
    if request.method == "GET":
        form.full_name.data = member["full_name"]
        form.email.data = member["email"]
        form.employee_number.data = member["employee_number"]
        form.department.data = member["department"]
    if form.validate_on_submit():
        execute(
            "faculty_update_user",
            {
                "user_id": member["user_id"],
                "full_name": form.full_name.data.strip(),
                "email": form.email.data.strip().lower(),
                "password_hash": _password_hash(form),
            },
        )
        execute(
            "faculty_update_profile",
            {
                "faculty_id": faculty_id,
                "employee_number": form.employee_number.data.strip(),
                "department": form.department.data.strip(),
            },
        )
        response = _finish_write(
            "Faculty member updated.",
            "Email or employee number is already in use.",
            "management.faculty",
        )
        if response:
            return response
    return render_template("person_form.html", form=form, kind="faculty", editing=True)


@management_bp.post("/faculty/<int:faculty_id>/delete")
@roles_required("admin")
def faculty_delete(faculty_id):
    member = _load_faculty(faculty_id)
    subject_count = fetch_one(
        "faculty_subject_count", {"faculty_id": faculty_id}
    )["total"]
    if subject_count:
        flash("This faculty member is assigned to subjects and cannot be deleted.", "error")
        return redirect(url_for("management.faculty"))
    execute("faculty_delete_profile", {"faculty_id": faculty_id})
    execute("user_delete", {"user_id": member["user_id"]})
    response = _finish_write(
        "Faculty member deleted.",
        "The faculty member is still referenced and cannot be deleted.",
        "management.faculty",
    )
    return response or redirect(url_for("management.faculty"))


@management_bp.route("/subjects")
@roles_required("admin", "faculty")
def subjects():
    search = request.args.get("search", "").strip()[:100]
    semester_text = request.args.get("semester", "").strip()
    semester = None
    if semester_text:
        try:
            semester = int(semester_text)
        except ValueError:
            abort(400, description="Semester must be between 1 and 8.")
        if not 1 <= semester <= 8:
            abort(400, description="Semester must be between 1 and 8.")
    faculty_user_id = current_user.user_id if current_user.role == "faculty" else None
    return render_template(
        "subjects.html",
        subjects=fetch_all(
            "subject_list",
            {
                "search": search,
                "semester": semester,
                "faculty_user_id": faculty_user_id,
            },
        ),
        search=search,
        semester=semester_text,
    )


def _subject_form():
    form = SubjectForm()
    form.faculty_id.choices = [(0, "Select a faculty member")] + [
        (member["faculty_id"], f'{member["full_name"]} ({member["employee_number"]})')
        for member in fetch_all("faculty_choices")
    ]
    return form


@management_bp.route("/subjects/new", methods=["GET", "POST"])
@roles_required("admin")
def subject_create():
    form = _subject_form()
    if form.validate_on_submit():
        execute(
            "subject_insert",
            {
                "subject_code": form.subject_code.data.strip().upper(),
                "name": form.name.data.strip(),
                "credits": Decimal(form.credits.data),
                "semester": form.semester.data,
                "faculty_id": form.faculty_id.data,
            },
        )
        response = _finish_write(
            "Subject created.",
            "Subject code already exists or the selected faculty is unavailable.",
            "management.subjects",
        )
        if response:
            return response
    return render_template("subject_form.html", form=form, editing=False)


@management_bp.route("/subjects/<int:subject_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def subject_edit(subject_id):
    subject = _load_subject(subject_id)
    form = _subject_form()
    if request.method == "GET":
        form.subject_code.data = subject["subject_code"]
        form.name.data = subject["name"]
        form.credits.data = subject["credits"]
        form.semester.data = subject["semester"]
        form.faculty_id.data = subject["faculty_id"]
    if form.validate_on_submit():
        execute(
            "subject_update",
            {
                "subject_id": subject_id,
                "subject_code": form.subject_code.data.strip().upper(),
                "name": form.name.data.strip(),
                "credits": Decimal(form.credits.data),
                "semester": form.semester.data,
                "faculty_id": form.faculty_id.data,
            },
        )
        response = _finish_write(
            "Subject updated.",
            "Subject code already exists or the selected faculty is unavailable.",
            "management.subjects",
        )
        if response:
            return response
    return render_template("subject_form.html", form=form, editing=True)


@management_bp.route("/enrollments", methods=["GET", "POST"])
@roles_required("admin", "faculty")
def enrollments():
    faculty_user_id = current_user.user_id if current_user.role == "faculty" else None
    form = None
    if current_user.role == "admin":
        form = EnrollmentForm()
        form.student_id.choices = [(student["student_id"], student["full_name"]) for student in fetch_all("student_choices")]
        form.subject_id.choices = [
            (subject["subject_id"], f'{subject["subject_code"]} - {subject["name"]} (semester {subject["semester"]})')
            for subject in fetch_all("subject_choices")
        ]
    if request.method == "POST":
        if current_user.role != "admin":
            abort(403)
        if form.validate_on_submit():
            try:
                execute(
                    "enrollment_insert",
                    {
                        "student_id": form.student_id.data,
                        "subject_id": form.subject_id.data,
                        "term": form.term.data.strip(),
                    },
                )
                response = _finish_write(
                    "Student enrolled.",
                    "That student is already enrolled in this subject for the selected term.",
                    "management.enrollments",
                )
                if response:
                    return response
            except IntegrityError:
                db.session.rollback()
                flash("Enrollment already exists or a selected record is unavailable.", "error")
    search = request.args.get("search", "").strip()[:100]
    rows = fetch_all(
        "enrollment_list",
        {"search": search, "faculty_user_id": faculty_user_id},
    )
    return render_template(
        "enrollments.html",
        enrollments=rows,
        search=search,
        form=form,
    )


@management_bp.post("/enrollments/<int:enrollment_id>/delete")
@roles_required("admin")
def enrollment_delete(enrollment_id):
    if fetch_one("enrollment_detail", {"enrollment_id": enrollment_id}) is None:
        abort(404)
    attendance_count = fetch_one(
        "enrollment_attendance_count", {"enrollment_id": enrollment_id}
    )["total"]
    if attendance_count:
        flash("This enrollment has attendance history and cannot be removed.", "error")
        return redirect(url_for("management.enrollments"))
    execute("enrollment_delete", {"enrollment_id": enrollment_id})
    response = _finish_write(
        "Enrollment removed.",
        "The enrollment is referenced by other records and cannot be removed.",
        "management.enrollments",
    )
    return response or redirect(url_for("management.enrollments"))
