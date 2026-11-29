from app.models import User


def test_registration_hashes_password_and_login_works(client, app):
    response = client.post(
        "/register",
        data={
            "name": "New User",
            "email": "NEW@example.com",
            "password": "a-very-secure-password",
            "confirm_password": "a-very-secure-password",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"account is ready" in response.data
    with app.app_context():
        account = User.query.filter_by(email="new@example.com").one()
        assert account.password_hash != "a-very-secure-password"
        assert account.check_password("a-very-secure-password")

    response = client.post(
        "/login",
        data={"email": "new@example.com", "password": "a-very-secure-password"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Your latest requests" in response.data


def test_duplicate_registration_and_short_password_are_rejected(client, user):
    response = client.post(
        "/register",
        data={
            "name": "Duplicate",
            "email": user.email,
            "password": "a-very-secure-password",
            "confirm_password": "a-very-secure-password",
        },
    )
    assert b"already exists" in response.data

    response = client.post(
        "/register",
        data={
            "name": "Short",
            "email": "short@example.com",
            "password": "tiny",
            "confirm_password": "tiny",
        },
    )
    assert b"between 12 and 128 characters" in response.data


def test_login_rejects_bad_credentials(client, user):
    response = client.post(
        "/login",
        data={"email": user.email, "password": "incorrect-password"},
    )
    assert b"email address or password is incorrect" in response.data
