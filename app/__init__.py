import os

import click
from dotenv import load_dotenv
from flask import Flask
from flask_wtf.csrf import CSRFProtect
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.engine import URL
from werkzeug.security import generate_password_hash

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


def _database_url():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    required = ("MYSQL_USER", "MYSQL_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(
            "Set DATABASE_URL or both MYSQL_USER and MYSQL_PASSWORD."
        )

    return URL.create(
        "mysql+pymysql",
        username=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "ewaste_db"),
        query={"charset": "utf8mb4"},
    )


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__)
    configured_database_uri = (test_config or {}).get("SQLALCHEMY_DATABASE_URI")
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=configured_database_uri or _database_url(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        APP_BASE_URL=os.getenv("APP_BASE_URL"),
        MAIL_SERVER=os.getenv("MAIL_SERVER"),
        MAIL_PORT=int(os.getenv("MAIL_PORT", "587")),
        MAIL_USE_TLS=os.getenv("MAIL_USE_TLS", "true").lower() == "true",
        MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
        MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
        MAIL_DEFAULT_SENDER=os.getenv("MAIL_DEFAULT_SENDER"),
        PASSWORD_RESET_TOKEN_MAX_AGE=int(
            os.getenv("PASSWORD_RESET_TOKEN_MAX_AGE", "3600")
        ),
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY to a long, random value before starting.")

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.admin import admin_bp
    from app.auth import auth_bp
    from app.main import main_bp
    from app.team import team_bp
    from app.models import User

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(team_bp, url_prefix="/team")

    @app.context_processor
    def inject_categories():
        from app.forms import CATEGORIES

        from app.workflow import STATUS_LABELS

        return {
            "category_labels": dict(CATEGORIES),
            "status_labels": STATUS_LABELS,
        }

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.cli.command("init-db")
    def init_db():
        """Create application tables in the configured database."""
        db.create_all()
        click.echo("Database tables created.")

    def create_staff_account(email, name, role, role_title):
        from getpass import getpass

        from app.models import User

        email = email.strip().lower()
        if User.query.filter_by(email=email).first():
            raise click.ClickException("An account with that email already exists.")

        password = getpass("Password (minimum 12 characters): ")
        confirmation = getpass("Confirm password: ")
        if len(password) < 12:
            raise click.ClickException("Password must be at least 12 characters.")
        if password != confirmation:
            raise click.ClickException("Passwords do not match.")

        staff_user = User(name=name.strip(), email=email, role=role)
        staff_user.password_hash = generate_password_hash(password)
        db.session.add(staff_user)
        db.session.commit()
        click.echo(f"{role_title} account created.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt="Admin name")
    def create_admin(email, name):
        """Create an administrator account, prompting for its password."""
        create_staff_account(email, name, "admin", "Administrator")

    @app.cli.command("create-collector")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt="Collection team member name")
    def create_collector(email, name):
        """Create a collection team account, prompting for its password."""
        create_staff_account(email, name, "collector", "Collection team")

    return app
