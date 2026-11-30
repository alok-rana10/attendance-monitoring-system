import re
from functools import wraps
from urllib.parse import urljoin, urlsplit

import click
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager
from app.forms import LoginForm
from app.models import User
from app.sql_queries import execute, fetch_one

auth_bp = Blueprint("auth", __name__)


@login_manager.user_loader
def load_user(user_id):
    if not user_id or not user_id.isdecimal():
        return None
    user = db.session.get(User, int(user_id))
    return user if user is not None and user.is_active else None


def roles_required(*roles):
    def decorate(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorate


def _safe_next_url(target):
    if not target:
        return None
    referrer = urlsplit(request.host_url)
    candidate = urlsplit(urljoin(request.host_url, target))
    if candidate.scheme in {"http", "https"} and candidate.netloc == referrer.netloc:
        return target
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = fetch_one("auth_user_by_email", {"email": email})
        if (
            user
            and user["is_active"]
            and user["password_hash"]
            and check_password_hash(user["password_hash"], form.password.data)
        ):
            account = User(
                user_id=user["user_id"],
                full_name=user["full_name"],
                email=user["email"],
                role=user["role"],
                is_active=user["is_active"],
            )
            session.clear()
            login_user(account, remember=form.remember.data, fresh=True)
            flash("Welcome back.", "success")
            return redirect(_safe_next_url(request.args.get("next")) or url_for("dashboard"))
        flash("The email or password is incorrect, or the account is inactive.", "error")
    return render_template("login.html", form=form)


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


def register_auth_cli(app):
    @app.cli.command("create-admin")
    def create_admin():
        """Create the first or an additional administrator account."""
        full_name = click.prompt("Administrator name").strip()
        email = click.prompt("Administrator email").strip().lower()
        if not full_name or len(full_name) > 120:
            raise click.ClickException("Name must contain 1 to 120 characters.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 254:
            raise click.ClickException("Enter a valid email address (maximum 254 characters).")
        password = click.prompt(
            "Password (12+ characters, letters and numbers)",
            hide_input=True,
            confirmation_prompt=True,
        )
        if (
            len(password) < 12
            or len(password) > 128
            or not re.search(r"[A-Za-z]", password)
            or not re.search(r"\d", password)
        ):
            raise click.ClickException("Password must be 12-128 characters and contain a letter and number.")
        try:
            execute(
                "create_admin",
                {
                    "full_name": full_name,
                    "email": email,
                    "password_hash": generate_password_hash(password),
                },
            )
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException("That email address already has an account.") from error
        click.echo("Administrator account created.")

    @app.cli.command("set-user-password")
    @click.argument("email")
    def set_user_password(email):
        """Set a password for an existing active account."""
        normalized_email = email.strip().lower()
        password = click.prompt(
            "New password (12+ characters, letters and numbers)",
            hide_input=True,
            confirmation_prompt=True,
        )
        if (
            len(password) < 12
            or len(password) > 128
            or not re.search(r"[A-Za-z]", password)
            or not re.search(r"\d", password)
        ):
            raise click.ClickException("Password must be 12-128 characters and contain a letter and number.")
        result = execute(
            "user_set_password",
            {
                "email": normalized_email,
                "password_hash": generate_password_hash(password),
            },
        )
        if result.rowcount != 1:
            db.session.rollback()
            raise click.ClickException("No active account exists with that email address.")
        db.session.commit()
        click.echo("Password updated.")
