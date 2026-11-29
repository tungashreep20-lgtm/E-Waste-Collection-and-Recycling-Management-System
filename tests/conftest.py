import os
from types import SimpleNamespace

import pytest
from dotenv import load_dotenv
from sqlalchemy import inspect
from sqlalchemy.engine import URL

from app import create_app, db

load_dotenv()


@pytest.fixture
def app():
    test_database = os.getenv("MYSQL_TEST_DATABASE")
    if not test_database:
        raise RuntimeError("Set MYSQL_TEST_DATABASE to a dedicated MySQL test database.")
    if test_database == os.getenv("MYSQL_DATABASE", "ewaste_db"):
        raise RuntimeError(
            "MYSQL_TEST_DATABASE must be different from MYSQL_DATABASE; "
            "the test suite drops its tables."
        )

    required = ("MYSQL_USER", "MYSQL_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(
            "Set MYSQL_USER and MYSQL_PASSWORD before running the MySQL test suite."
        )

    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-deployment",
            "SQLALCHEMY_DATABASE_URI": URL.create(
                "mysql+pymysql",
                username=os.environ["MYSQL_USER"],
                password=os.environ["MYSQL_PASSWORD"],
                host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                port=int(os.getenv("MYSQL_PORT", "3306")),
                database=test_database,
                query={"charset": "utf8mb4"},
            ),
            "SQLALCHEMY_TRACK_MODIFICATIONS": False,
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        existing_tables = inspect(db.engine).get_table_names()
        if existing_tables:
            raise RuntimeError(
                "MYSQL_TEST_DATABASE must be empty before tests run; "
                f"found existing tables: {', '.join(existing_tables)}."
            )
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    from app.models import User

    with app.app_context():
        account = User(name="Test User", email="user@example.com")
        account.set_password("a-secure-test-password")
        db.session.add(account)
        db.session.commit()
        return SimpleNamespace(id=account.id, email=account.email)


@pytest.fixture
def admin(app):
    from app.models import User

    with app.app_context():
        account = User(name="Test Admin", email="admin@example.com", role="admin")
        account.set_password("a-secure-admin-password")
        db.session.add(account)
        db.session.commit()
        return SimpleNamespace(id=account.id, email=account.email)


@pytest.fixture
def collector(app):
    from app.models import User

    with app.app_context():
        account = User(
            name="Test Collector",
            email="collector@example.com",
            role="collector",
        )
        account.set_password("a-secure-collector-password")
        db.session.add(account)
        db.session.commit()
        return SimpleNamespace(id=account.id, email=account.email)
