import re

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    EmailField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
EMAIL_VALIDATORS = [
    DataRequired(),
    Length(max=254),
    Regexp(EMAIL_PATTERN, message="Enter a valid email address."),
]


class LoginForm(FlaskForm):
    email = EmailField("Email", validators=EMAIL_VALIDATORS)
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])
    remember = BooleanField("Remember me")
    submit = SubmitField("Sign in")


class PersonForm(FlaskForm):
    full_name = StringField(
        "Full name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    email = EmailField("Email", validators=EMAIL_VALIDATORS)
    password = PasswordField(
        "Initial / new password",
        validators=[
            Optional(),
            Length(min=12, max=128, message="Use at least 12 characters."),
        ],
        description="Required when creating an account; leave blank to keep the current password.",
    )


class StudentForm(PersonForm):
    student_number = StringField(
        "Student number",
        validators=[DataRequired(), Length(max=30)],
    )
    program = StringField("Program", validators=[DataRequired(), Length(max=100)])
    academic_year = IntegerField(
        "Academic year",
        validators=[InputRequired(), NumberRange(min=1, max=8)],
    )
    submit = SubmitField("Save student")

    def validate_password(self, field):
        if field.data and not re.search(r"[A-Za-z]", field.data):
            raise ValidationError("Password must contain at least one letter.")
        if field.data and not re.search(r"\d", field.data):
            raise ValidationError("Password must contain at least one number.")


class FacultyForm(PersonForm):
    employee_number = StringField(
        "Employee number",
        validators=[DataRequired(), Length(max=30)],
    )
    department = StringField("Department", validators=[DataRequired(), Length(max=100)])
    submit = SubmitField("Save faculty")

    def validate_password(self, field):
        if field.data and not re.search(r"[A-Za-z]", field.data):
            raise ValidationError("Password must contain at least one letter.")
        if field.data and not re.search(r"\d", field.data):
            raise ValidationError("Password must contain at least one number.")


class SubjectForm(FlaskForm):
    subject_code = StringField(
        "Subject code",
        validators=[DataRequired(), Length(max=20)],
    )
    name = StringField("Subject name", validators=[DataRequired(), Length(max=120)])
    credits = DecimalField(
        "Credits",
        places=1,
        validators=[InputRequired(), NumberRange(min=0.1, max=30)],
    )
    semester = IntegerField(
        "Semester",
        validators=[InputRequired(), NumberRange(min=1, max=8)],
    )
    faculty_id = SelectField(
        "Assigned faculty",
        coerce=int,
        validators=[InputRequired(), NumberRange(min=1)],
    )
    submit = SubmitField("Save subject")


class EnrollmentForm(FlaskForm):
    student_id = SelectField(
        "Student",
        coerce=int,
        validators=[InputRequired(), NumberRange(min=1)],
    )
    subject_id = SelectField(
        "Subject",
        coerce=int,
        validators=[InputRequired(), NumberRange(min=1)],
    )
    term = StringField("Term", validators=[DataRequired(), Length(max=20)])
    submit = SubmitField("Enroll student")
