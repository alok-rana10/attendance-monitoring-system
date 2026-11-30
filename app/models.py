from flask_login import UserMixin
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import relationship

from app.extensions import db

ID_TYPE = db.BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql")


class User(UserMixin, db.Model):
    __tablename__ = "users"

    user_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum("admin", "faculty", "student", name="user_role"),
        nullable=False,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = db.Column(db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp())

    student = relationship("Student", back_populates="user", uselist=False)
    faculty = relationship("Faculty", back_populates="user", uselist=False)

    def get_id(self):
        return str(self.user_id)


class Student(db.Model):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("academic_year BETWEEN 1 AND 8", name="ck_students_academic_year"),
    )

    student_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        ID_TYPE,
        db.ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        unique=True,
    )
    student_number = db.Column(db.String(30), nullable=False, unique=True)
    program = db.Column(db.String(100), nullable=False)
    academic_year = db.Column(
        db.SmallInteger().with_variant(mysql.TINYINT(unsigned=True), "mysql"),
        nullable=False,
    )

    user = relationship("User", back_populates="student")
    enrollments = relationship("Enrollment", back_populates="student")


class Faculty(db.Model):
    __tablename__ = "faculty"

    faculty_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        ID_TYPE,
        db.ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        unique=True,
    )
    employee_number = db.Column(db.String(30), nullable=False, unique=True)
    department = db.Column(db.String(100), nullable=False)

    user = relationship("User", back_populates="faculty")
    subjects = relationship("Subject", back_populates="faculty")


class Subject(db.Model):
    __tablename__ = "subjects"
    __table_args__ = (
        CheckConstraint("credits > 0 AND credits <= 30", name="ck_subjects_credits"),
        CheckConstraint("semester BETWEEN 1 AND 8", name="ck_subjects_semester"),
    )

    subject_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    subject_code = db.Column(db.String(20), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    credits = db.Column(db.Numeric(3, 1), nullable=False)
    semester = db.Column(
        db.SmallInteger().with_variant(mysql.TINYINT(unsigned=True), "mysql"),
        nullable=False,
    )
    faculty_id = db.Column(
        ID_TYPE,
        db.ForeignKey("faculty.faculty_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )

    faculty = relationship("Faculty", back_populates="subjects")
    enrollments = relationship("Enrollment", back_populates="subject")
    class_sessions = relationship("ClassSession", back_populates="subject")


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "subject_id", "term", name="uq_enrollments_student_subject_term"
        ),
        db.Index("ix_enrollments_subject_status", "subject_id", "status"),
    )

    enrollment_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    student_id = db.Column(
        ID_TYPE,
        db.ForeignKey("students.student_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    subject_id = db.Column(
        ID_TYPE,
        db.ForeignKey("subjects.subject_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    term = db.Column(db.String(20), nullable=False)
    enrollment_date = db.Column(
        db.Date, nullable=False, server_default=db.text("(CURRENT_DATE)")
    )
    status = db.Column(
        db.Enum("active", "completed", "withdrawn", name="enrollment_status"),
        nullable=False,
        default="active",
        server_default="active",
    )

    student = relationship("Student", back_populates="enrollments")
    subject = relationship("Subject", back_populates="enrollments")
    attendance_records = relationship("Attendance", back_populates="enrollment")


class ClassSession(db.Model):
    __tablename__ = "class_sessions"
    __table_args__ = (
        UniqueConstraint(
            "subject_id", "session_date", "start_time", name="uq_class_sessions_subject_time"
        ),
        CheckConstraint(
            "duration_minutes BETWEEN 1 AND 600",
            name="ck_class_sessions_duration",
        ),
    )

    session_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    subject_id = db.Column(
        ID_TYPE,
        db.ForeignKey("subjects.subject_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    session_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    duration_minutes = db.Column(
        db.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), "mysql"),
        nullable=False,
    )
    topic = db.Column(db.String(200))

    subject = relationship("Subject", back_populates="class_sessions")
    attendance_records = relationship("Attendance", back_populates="class_session")


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint(
            "enrollment_id", "session_id", name="uq_attendance_enrollment_session"
        ),
        db.Index("ix_attendance_session_status", "session_id", "status"),
    )

    attendance_id = db.Column(ID_TYPE, primary_key=True, autoincrement=True)
    enrollment_id = db.Column(
        ID_TYPE,
        db.ForeignKey("enrollments.enrollment_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    session_id = db.Column(
        ID_TYPE,
        db.ForeignKey("class_sessions.session_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    status = db.Column(
        db.Enum("present", "absent", "late", "excused", name="attendance_status"),
        nullable=False,
    )
    marked_at = db.Column(db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp())
    notes = db.Column(db.String(255))

    enrollment = relationship("Enrollment", back_populates="attendance_records")
    class_session = relationship("ClassSession", back_populates="attendance_records")
