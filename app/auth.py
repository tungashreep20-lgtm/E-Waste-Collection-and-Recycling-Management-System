import smtplib
from urllib.parse import urljoin, urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app import db
from app.forms import (
    LoginForm,
    PasswordResetForm,
    PasswordResetRequestForm,
    RegistrationForm,
)
from app.models import User
from app.password_reset import (
    PasswordResetConfigurationError,
    send_password_reset_email,
    user_from_reset_token,
)
from app.workflow import dashboard_endpoint_for

auth_bp = Blueprint("auth", __name__)


def _safe_redirect_target(target):
    if not target:
        return None
    base = urlparse(request.host_url)
    destination = urlparse(urljoin(request.host_url, target))
    if destination.scheme in ("http", "https") and destination.netloc == base.netloc:
        return target
    return None


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for(dashboard_endpoint_for(current_user)))
    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            form.email.errors.append("An account with that email already exists.")
        else:
            user = User(name=form.name.data.strip(), email=email)
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            flash("Your account is ready. Please sign in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(dashboard_endpoint_for(current_user)))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back.", "success")
            destination = _safe_redirect_target(request.args.get("next"))
            return redirect(destination or url_for(dashboard_endpoint_for(user)))
        flash("The email address or password is incorrect.", "error")
    return render_template("login.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = PasswordResetRequestForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        try:
            send_password_reset_email(email)
        except PasswordResetConfigurationError as error:
            flash(str(error), "error")
        except (OSError, smtplib.SMTPException) as error:
            current_app.logger.error(
                "Password reset email delivery failed (%s).",
                type(error).__name__,
            )
            flash(
                "If the email belongs to an account, reset instructions will be sent. "
                "If nothing arrives, contact the site administrator.",
                "info",
            )
            return redirect(url_for("auth.login"))
        else:
            flash(
                "If the email belongs to an account, reset instructions will be sent. "
                "If nothing arrives, contact the site administrator.",
                "info",
            )
            return redirect(url_for("auth.login"))
    return render_template("forgot_password.html", form=form)


@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    form = PasswordResetForm()
    if form.validate_on_submit():
        user = user_from_reset_token(form.token.data)
        if user is None:
            flash("That reset link is invalid or expired. Request a new one.", "error")
            return redirect(url_for("auth.forgot_password"))
        user.set_password(form.password.data)
        db.session.commit()
        flash("Your password has been reset. Sign in with your new password.", "success")
        return redirect(url_for("auth.login"))
    return render_template(
        "reset_password.html",
        form=form,
        expires_in_minutes=current_app.config["PASSWORD_RESET_TOKEN_MAX_AGE"] // 60,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    if current_user.is_authenticated:
        logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))
