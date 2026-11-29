# ReLoop — E-waste Collection and Recycling

A Flask and MySQL application for residents to submit electronics collection requests and track their status, with an administrator workflow for request review and recycling updates.

## Features

- Account registration, login, and Werkzeug password hashing.
- CSRF-protected forms, role-based administrator access, and secure session-cookie options.
- Collection requests with unique ReLoop IDs, category, quantity, pickup address, and notes.
- Private request history with a persistent status timeline and assigned collection-team member.
- Admin acceptance/rejection, collector assignment, status filtering, and database-derived queue statistics.
- Separate collection-team login and dashboard; members can update only their assigned pickups through pickup scheduled, collected, sent for recycling, and recycling completed.
- MySQL configuration through environment variables, plus MySQL-backed automated tests.
- Docker Compose deployment and GitHub Actions test automation.

## Project layout

```text
app/                    Flask app, routes, models, forms, templates, static assets
database/schema.sql     MySQL schema reference
tests/                  Pytest application tests
.github/workflows/      GitHub Actions CI
Dockerfile              Container image
docker-compose.yml      Application and MySQL services
requirements.txt        Python dependencies
wsgi.py                 Gunicorn entry point
```

## Local setup

Requirements: Python 3.11+ and MySQL 8.0+.

1. Apply the schema as a MySQL administrator from the project directory. MySQL prompts for the root password; do not put it in the command:

   ```powershell
   cmd /c '"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" --host=127.0.0.1 --user=root --password < database\schema.sql'
   ```

   The schema creates `ewaste_db` and its tables without dropping existing data.
2. In a MySQL root session, create a separate test database and a dedicated app account. Replace the password placeholder with a unique random password, and use a different username if `ewaste_app_local` already exists:

   ```sql
   CREATE DATABASE IF NOT EXISTS ewaste_test_db
     CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'ewaste_app_local'@'localhost'
     IDENTIFIED BY 'REPLACE_WITH_A_UNIQUE_RANDOM_PASSWORD';
   GRANT ALL PRIVILEGES ON ewaste_db.* TO 'ewaste_app_local'@'localhost';
   GRANT ALL PRIVILEGES ON ewaste_test_db.* TO 'ewaste_app_local'@'localhost';
   ```

   The app account is not the root account. The test database must be disposable; the test fixture creates and drops its tables.
3. Create and activate a virtual environment, then install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   py -m pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set a unique `SECRET_KEY`, plus `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_TEST_DATABASE`, `MYSQL_USER`, and `MYSQL_PASSWORD`. Use the same username and password chosen in the SQL above. `.env` is loaded automatically and is ignored by Git. You can instead provide a complete `DATABASE_URL` for the application connection. Do not commit credentials.

   To enable password recovery, also set `APP_BASE_URL`, `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_DEFAULT_SENDER` to your SMTP provider's settings. For local use, `APP_BASE_URL` should be `http://127.0.0.1:5000`; use your public HTTPS address in production. Keep the SMTP password in `.env` or a secrets manager, never in source control. The app does not send reset links until SMTP is configured.

   If you prefer environment variables instead of `.env`, configure them in PowerShell (replace every example value; do not use these values for a real deployment):

   ```powershell
   $env:SECRET_KEY = "replace-with-a-long-random-secret"
   $env:MYSQL_HOST = "127.0.0.1"
   $env:MYSQL_PORT = "3306"
   $env:MYSQL_DATABASE = "ewaste_db"
   $env:MYSQL_TEST_DATABASE = "ewaste_test_db"
   $env:MYSQL_USER = "ewaste_app_local"
   $env:MYSQL_PASSWORD = "replace-with-your-database-password"
   ```

5. Create application tables and an administrator:

   ```powershell
   flask --app wsgi:app init-db
   flask --app wsgi:app create-admin
   ```

   The administrator command prompts for name, email, and a password of at least 12 characters. Public registration always creates standard user accounts. Create collection-team logins through the trusted server console:

   ```powershell
   flask --app wsgi:app create-collector
   ```

   Run the collector command once for each collection-team member; it prompts for a name, email, and password.

6. Start the development server:

   ```powershell
   flask --app wsgi:app run --debug
   ```

   Visit `http://127.0.0.1:5000`. Do not use Flask's debug server for a public deployment.

## Database setup

The app expects MySQL-compatible credentials from `MYSQL_USER` and `MYSQL_PASSWORD`, and optionally `MYSQL_HOST`, `MYSQL_PORT`, and `MYSQL_DATABASE`. Set `SECRET_KEY` independently. `DATABASE_URL` can replace the individual MySQL settings. URL-encode special characters when constructing a URL yourself.

`flask --app wsgi:app init-db` creates tables from the SQLAlchemy models. `database/schema.sql` creates `ewaste_db` and its tables. `create_all` is for initial table creation, not schema migration.

For an existing database, take and verify a backup before applying migrations. The request-ID migration (`database/migrations/20261129_add_request_codes.sql`) adds and backfills unique codes without deleting requests. This workflow upgrade is a separate one-time migration: run `database/migrations/20261129_add_approval_collection_workflow.sql` against the application database before deploying this version. It adds the collector assignment and status-history table, expands role/status constraints, maps legacy status names to their equivalent workflow stages, and records each existing request's current status as a migration-time baseline. Historical changes that were not previously stored cannot be reconstructed. Neither migration deletes user accounts or requests; do not rerun these one-time SQL files.

## Tests

Tests connect to the dedicated MySQL database named by `MYSQL_TEST_DATABASE`. The test fixture creates and drops its tables, so never point this variable at a database containing application data:

```powershell
py -m pytest -q
```

The suite covers registration, password hashing, login, request validation and privacy, request-ID uniqueness, admin decisions and assignment, complete collector status progression, user status timelines, dashboard statistics, and role-based access. It refuses to run if the test database is missing from configuration or equals the application database.

## Password recovery

The sign-in page links to an email-based password reset. Reset requests do not reveal whether an email belongs to an account. Links expire after `PASSWORD_RESET_TOKEN_MAX_AGE` seconds (one hour by default), become invalid after a password change, and carry the signed token in the URL fragment so it is not sent in HTTP requests or access logs. Configure SMTP as described above before relying on password recovery.

## Docker

1. Copy `.env.example` to `.env` and replace all example secrets with unique values. Never commit `.env`.
2. Build and start the app and MySQL:

   ```powershell
   docker compose up --build -d
   ```

   Compose waits for MySQL health, creates the application tables, then starts Gunicorn. Open `http://localhost:8000`.
3. Create an administrator interactively:

   ```powershell
   docker compose exec web flask --app wsgi:app create-admin
   ```

4. Follow logs or stop the services:

   ```powershell
   docker compose logs -f web
   docker compose down
   ```

MySQL data is stored in the `mysql_data` named volume. `docker compose down -v` permanently removes that database volume; only run it when you intentionally want to delete the stored database.

## GitHub Actions and image publishing

The workflow at `.github/workflows/ci.yml` runs the tests against a MySQL 8 service on pushes and pull requests. After tests pass on `main` or `master`, it builds and publishes the container image to GitHub Container Registry (GHCR) as `ghcr.io/OWNER/REPOSITORY:latest` and a commit-SHA tag. The workflow uses the repository's `GITHUB_TOKEN`; no production database credentials are required.

To run the published image, configure a host with Docker and provide its runtime environment variables (`SECRET_KEY`, `MYSQL_HOST`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `COOKIE_SECURE`) through the host's secret manager. Point it at a managed MySQL 8 database and expose the web port behind HTTPS. A provider-specific deployment job (for example Azure, AWS, or a VPS) requires choosing that provider and its deployment credentials; none are assumed by this repository.

## Git and GitHub

Initialize and commit the project locally, then create an empty repository in your GitHub account and connect it as `origin`:

```powershell
git init
git add .
git commit -m "Build e-waste collection management system"
git branch -M main
git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the remote URL with your repository. Keep `.env` and all credentials out of Git; GitHub Actions will run the CI workflow automatically after the push.

## Deployment

- Deploy the Docker image with a managed MySQL 8 service or a secured MySQL deployment; provide `SECRET_KEY` and database credentials through the hosting platform's secret manager.
- Set `COOKIE_SECURE=true` when the service is only reachable through HTTPS. Terminate TLS at a trusted reverse proxy/load balancer and avoid exposing the MySQL port publicly.
- Use a unique, long `SECRET_KEY`, strong separate database credentials, backups, monitoring, and restricted database permissions. Rotate credentials if they are exposed.
- Create the first admin with the interactive Flask CLI command over a trusted deployment console. Do not enable public admin registration.
- Apply schema changes through reviewed database migrations and test restore procedures before production changes.

## Security notes

Passwords are stored as Werkzeug password hashes; plaintext passwords are never saved. Authentication forms use Flask-WTF CSRF protection. Admin endpoints require an authenticated admin, users can only see their own requests, and the status workflow validates every transition. Production security still requires HTTPS, secret management, dependency updates, backups, and operational monitoring.
