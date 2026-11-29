import smtplib
from urllib.parse import urlsplit


def _configure_mail(app):
    app.config.update(
        APP_BASE_URL="https://reloop.example",
        MAIL_SERVER="smtp.example",
        MAIL_PORT=587,
        MAIL_USE_TLS=True,
        MAIL_USERNAME="reset-sender",
        MAIL_PASSWORD="test-smtp-password",
        MAIL_DEFAULT_SENDER="noreply@reloop.example",
        PASSWORD_RESET_TOKEN_MAX_AGE=3600,
    )


def test_email_reset_changes_password_and_invalidates_the_token(
    client, app, user, monkeypatch, caplog
):
    sent_messages = []

    class SmtpStub:
        def __init__(self, _server, _port, timeout):
            assert timeout == 10

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def starttls(self, context):
            assert context is not None

        def login(self, username, password):
            assert username == "reset-sender"
            assert password == "test-smtp-password"

        def send_message(self, message):
            sent_messages.append(message)

    _configure_mail(app)
    monkeypatch.setattr("app.password_reset.smtplib.SMTP", SmtpStub)
    login_page = client.get("/login")
    forgot_page = client.get("/forgot-password")
    assert b"Forgot your password?" in login_page.data
    assert b"Send reset instructions" in forgot_page.data

    response = client.post(
        "/forgot-password",
        data={"email": user.email.upper()},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"If the email belongs to an account" in response.data
    assert len(sent_messages) == 1
    reset_link = next(
        line
        for line in sent_messages[0].get_content().splitlines()
        if line.startswith("https://")
    )
    parsed_link = urlsplit(reset_link)
    token = parsed_link.fragment
    assert parsed_link.path == "/reset-password"
    assert parsed_link.query == ""
    assert token
    assert token.encode() not in response.data
    assert token not in caplog.text

    response = client.get("/reset-password#" + token)
    assert response.status_code == 200
    assert b'id="password-reset-token"' in response.data
    response = client.post(
        "/reset-password",
        data={
            "token": token,
            "password": "a-new-secure-password",
            "confirm_password": "a-new-secure-password",
        },
        follow_redirects=True,
    )
    assert b"password has been reset" in response.data

    response = client.post(
        "/login",
        data={"email": user.email, "password": "a-new-secure-password"},
        follow_redirects=True,
    )
    assert b"Your latest requests" in response.data

    client.post("/logout")
    response = client.post(
        "/reset-password",
        data={
            "token": token,
            "password": "another-new-password",
            "confirm_password": "another-new-password",
        },
        follow_redirects=True,
    )
    assert b"reset link is invalid or expired" in response.data
    with app.app_context():
        from app.models import User

        account = User.query.filter_by(email=user.email).one()
        assert account.check_password("a-new-secure-password")


def test_unknown_email_gets_generic_response_and_missing_mail_config_is_explicit(
    client, app, user, monkeypatch
):
    _configure_mail(app)
    requested_addresses = []
    monkeypatch.setattr(
        "app.auth.send_password_reset_email",
        lambda email: requested_addresses.append(email),
    )
    existing = client.post(
        "/forgot-password",
        data={"email": user.email},
        follow_redirects=True,
    )
    unknown = client.post(
        "/forgot-password",
        data={"email": "not-registered@example.com"},
        follow_redirects=True,
    )

    generic_message = b"If the email belongs to an account, reset instructions will be sent."
    assert generic_message in existing.data
    assert generic_message in unknown.data
    assert requested_addresses == [user.email, "not-registered@example.com"]

    monkeypatch.undo()
    app.config["MAIL_SERVER"] = None
    response = client.post(
        "/forgot-password",
        data={"email": user.email},
    )
    assert b"Password reset email is not configured" in response.data


def test_smtp_failure_is_logged_without_logging_the_reset_token(
    client, app, user, monkeypatch, caplog
):
    _configure_mail(app)
    tokens = []

    class FailingSmtpStub:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def starttls(self, **_kwargs):
            pass

        def login(self, *_args):
            pass

        def send_message(self, message):
            reset_link = next(
                line
                for line in message.get_content().splitlines()
                if line.startswith("https://")
            )
            token = urlsplit(reset_link).fragment
            tokens.append(token)
            raise smtplib.SMTPException(f"mail delivery failed for reset token {token}")

    monkeypatch.setattr("app.password_reset.smtplib.SMTP", FailingSmtpStub)
    response = client.post(
        "/forgot-password",
        data={"email": user.email},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"If the email belongs to an account" in response.data
    assert tokens and tokens[0] not in caplog.text
    assert "SMTPException" in caplog.text
