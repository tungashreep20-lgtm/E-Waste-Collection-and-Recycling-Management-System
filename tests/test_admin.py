from app import db
from app.models import CollectionRequest, User


def _login_admin(client):
    return client.post(
        "/login",
        data={"email": "admin@example.com", "password": "a-secure-admin-password"},
    )


def test_admin_can_accept_and_assign_request(client, app, admin, user, collector):
    with app.app_context():
        request_record = CollectionRequest(
            user_id=user.id,
            category="batteries",
            quantity_kg=2,
            pickup_address="8 Cedar Road",
        )
        db.session.add(request_record)
        db.session.commit()
        request_id = request_record.id

    login_response = _login_admin(client)
    assert login_response.status_code == 302
    with app.app_context():
        assert db.session.get(CollectionRequest, request_id) is not None
    response = client.post(
        f"/admin/requests/{request_id}/decision", data={"decision": "accepted"}
    )
    assert response.status_code == 302
    response = client.post(
        f"/admin/requests/{request_id}/assign",
        data={"collector_id": collector.id},
    )
    assert response.status_code == 302
    response = client.post(
        f"/admin/requests/{request_id}/status",
        data={"status": "pickup_scheduled"},
    )
    assert response.status_code == 302

    with app.app_context():
        request_record = db.session.get(CollectionRequest, request_id)
        assert request_record.status == "pickup_scheduled"
        assert request_record.assigned_to_id == collector.id


def test_admin_rejects_invalid_transitions_and_users_cannot_manage_requests(
    client, app, admin, user
):
    with app.app_context():
        request_record = CollectionRequest(
            user_id=user.id,
            category="phones",
            quantity_kg=1,
            pickup_address="Private address",
            status="submitted",
        )
        db.session.add(request_record)
        db.session.commit()
        request_id = request_record.id

    _login_admin(client)
    response = client.post(
        f"/admin/requests/{request_id}/status",
        data={"status": "recycling_completed"},
        follow_redirects=True,
    )
    assert b"status update was invalid" in response.data

    client.post("/logout")
    client.post(
        "/login",
        data={"email": user.email, "password": "a-secure-test-password"},
    )
    response = client.get("/admin/")
    assert response.status_code == 403
    assert client.get("/team/").status_code == 403


def test_create_admin_cli_hashes_password(app, monkeypatch):
    monkeypatch.setattr("getpass.getpass", lambda _prompt: "secure-created-password")
    result = app.test_cli_runner().invoke(
        args=[
            "create-admin",
            "--email",
            "created-admin@example.com",
            "--name",
            "Created Admin",
        ]
    )

    assert result.exit_code == 0, result.output
    with app.app_context():
        account = User.query.filter_by(email="created-admin@example.com").one()
        assert account.is_admin
        assert account.check_password("secure-created-password")


def test_admin_dashboard_shows_database_statistics_and_can_reject_request(
    client, app, admin, user
):
    with app.app_context():
        request_record = CollectionRequest(
            user_id=user.id,
            category="phones",
            quantity_kg=1,
            pickup_address="5 River Road",
        )
        db.session.add(request_record)
        db.session.commit()
        request_id = request_record.id

    _login_admin(client)
    response = client.get("/admin/")
    assert b"RE1001" in response.data
    assert b"Total requests" in response.data
    assert b"Pending requests" in response.data
    assert b"Accepted requests" in response.data
    assert b"<strong>1</strong>" in response.data

    response = client.post(
        f"/admin/requests/{request_id}/decision", data={"decision": "rejected"}
    )
    assert response.status_code == 302
    with app.app_context():
        request_record = db.session.get(CollectionRequest, request_id)
        assert request_record.status == "rejected"
