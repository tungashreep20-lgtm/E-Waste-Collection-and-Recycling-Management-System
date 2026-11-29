import hashlib
import hmac
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlsplit

from flask import current_app, url_for
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app import db
from app.models import User


class PasswordResetConfigurationError(RuntimeError):
    pass


def _mail_config():
    config = current_app.config
    missing = [
        key
        for key in ("MAIL_SERVER", "MAIL_DEFAULT_SENDER", "APP_BASE_URL")
        if not config.get(key)
    ]
    if config.get("MAIL_USERNAME") and not config.get("MAIL_PASSWORD"):
        missing.append("MAIL_PASSWORD")
    if config.get("MAIL_PASSWORD") and not config.get("MAIL_USERNAME"):
        missing.append("MAIL_USERNAME")
    if missing:
        raise PasswordResetConfigurationError(
            "Password reset email is not configured. Set the required mail settings."
        )

    sender = config["MAIL_DEFAULT_SENDER"]
    if "\r" in sender or "\n" in sender:
        raise PasswordResetConfigurationError(
            "MAIL_DEFAULT_SENDER must be a single-line email address."
        )
    base_url = config["APP_BASE_URL"]
    parsed_base_url = urlsplit(base_url)
    if (
        parsed_base_url.scheme not in {"http", "https"}
        or not parsed_base_url.netloc
        or parsed_base_url.username
        or parsed_base_url.password
        or parsed_base_url.query
        or parsed_base_url.fragment
    ):
        raise PasswordResetConfigurationError(
            "APP_BASE_URL must be an absolute HTTP or HTTPS URL without a query or fragment."
        )
    if parsed_base_url.scheme == "http" and parsed_base_url.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise PasswordResetConfigurationError(
            "APP_BASE_URL must use HTTPS outside local development."
        )
    if not config["MAIL_USE_TLS"]:
        raise PasswordResetConfigurationError(
            "Password reset email requires MAIL_USE_TLS=true."
        )
    return config


def _serializer():
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"],
        salt="reloop-password-reset-v1",
    )


def _password_version(password_hash):
    secret = current_app.config["SECRET_KEY"]
    secret_bytes = secret.encode("utf-8") if isinstance(secret, str) else secret
    return hmac.new(
        secret_bytes,
        password_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def user_from_reset_token(token):
    if not token:
        return None
    try:
        payload = _serializer().loads(
            token,
            max_age=current_app.config["PASSWORD_RESET_TOKEN_MAX_AGE"],
        )
    except BadSignature:
        return None
    if not isinstance(payload, dict):
        return None
    user_id = payload.get("user_id")
    version = payload.get("password_version")
    if not isinstance(user_id, int) or isinstance(user_id, bool):
        return None
    user = db.session.get(User, user_id)
    if user is None or not isinstance(version, str):
        return None
    if not hmac.compare_digest(version, _password_version(user.password_hash)):
        return None
    return user


def send_password_reset_email(email):
    config = _mail_config()
    user = User.query.filter_by(email=email).first()
    if user is None:
        return

    token = _serializer().dumps(
        {
            "user_id": user.id,
            "password_version": _password_version(user.password_hash),
        }
    )
    reset_path = url_for("auth.reset_password")
    reset_url = f"{config['APP_BASE_URL'].rstrip('/')}{reset_path}#{token}"
    message = EmailMessage()
    message["Subject"] = "Reset your ReLoop password"
    message["From"] = config["MAIL_DEFAULT_SENDER"]
    message["To"] = email
    message.set_content(
        "We received a request to reset the password for your ReLoop account.\n\n"
        f"Open this link to set a new password. It expires in "
        f"{config['PASSWORD_RESET_TOKEN_MAX_AGE'] // 60} minutes:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )

    with smtplib.SMTP(
        config["MAIL_SERVER"],
        config["MAIL_PORT"],
        timeout=10,
    ) as server:
        if config["MAIL_USE_TLS"]:
            server.starttls(context=ssl.create_default_context())
        if config["MAIL_USERNAME"]:
            server.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
        server.send_message(message)
