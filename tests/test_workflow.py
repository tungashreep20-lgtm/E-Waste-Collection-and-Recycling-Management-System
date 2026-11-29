import re

from app import db
from app.models import CollectionRequest, RequestStatusHistory


def _login(client, email, password):
    return client.post("/login", data={"email": email, "password": password})


def _submit_request(client, category, address):
    return client.post(
        "/requests/new",
        data={
            "category": category,
            "quantity_kg": "2.50",
            "pickup_address": address,
        },
    )


def _stat_values(response):
    return re.findall(
        r'<article class="stat-card"><span>.*?</span><strong>(.*?)</strong>',
        response.get_data(as_text=True),
    )


def test_complete_user_admin_collection_team_workflow(
    client, app, user, admin, collector
):
    _login(client, user.email, "a-secure-test-password")
    _submit_request(client, "computers", "1 Green Street")
    _submit_request(client, "phones", "2 Green Street")
    with app.app_context():
        requests = CollectionRequest.query.order_by(CollectionRequest.id).all()
        first_id, second_id = requests[0].id, requests[1].id
        assert [item.request_code for item in requests] == ["RE1001", "RE1002"]

    client.post("/logout")
    _login(client, admin.email, "a-secure-admin-password")
    response = client.get("/admin/")
    assert response.status_code == 200
    assert b"Pending requests" in response.data
    assert b"RE1001" in response.data and b"RE1002" in response.data
    assert b"1 Green Street" in response.data

    response = client.post(
        f"/admin/requests/{first_id}/decision", data={"decision": "accepted"}
    )
    assert response.status_code == 302
    response = client.post(
        f"/admin/requests/{second_id}/decision", data={"decision": "rejected"}
    )
    assert response.status_code == 302
    response = client.get("/admin/")
    assert _stat_values(response) == ["2", "0", "1", "1", "0"]
    rejected_queue = client.get("/admin/?status=rejected")
    assert b"RE1002" in rejected_queue.data
    assert b"RE1001" not in rejected_queue.data

    response = client.post(
        f"/admin/requests/{first_id}/assign", data={"collector_id": user.id}
    )
    assert response.status_code == 302
    with app.app_context():
        first_request = db.session.get(CollectionRequest, first_id)
        assert first_request.status == "accepted"
        assert first_request.assigned_to_id is None

    response = client.post(
        f"/admin/requests/{first_id}/assign", data={"collector_id": collector.id}
    )
    assert response.status_code == 302
    with app.app_context():
        first_request = db.session.get(CollectionRequest, first_id)
        assert first_request.status == "assigned"
        assert first_request.assigned_to_id == collector.id

    client.get("/admin/", follow_redirects=True)
    client.post("/logout")
    response = _login(client, collector.email, "a-secure-collector-password")
    assert response.location.endswith("/team/")
    team_dashboard = client.get("/team/")
    assert team_dashboard.status_code == 200
    assert b"RE1001" in team_dashboard.data
    assert b"RE1002" not in team_dashboard.data
    assert b"Active assigned pickups" in team_dashboard.data
    assert _stat_values(team_dashboard) == ["1", "0"]

    unauthorized = client.post(
        f"/team/requests/{second_id}/status", data={"status": "collected"}
    )
    assert unauthorized.status_code == 404
    assert client.get("/admin/").status_code == 403

    for next_status in (
        "pickup_scheduled",
        "collected",
        "sent_for_recycling",
        "recycling_completed",
    ):
        response = client.post(
            f"/team/requests/{first_id}/status", data={"status": next_status}
        )
        assert response.status_code == 302

    team_dashboard = client.get("/team/")
    assert b"Recycling completed" in team_dashboard.data
    assert _stat_values(team_dashboard) == ["0", "1"]

    client.post("/logout")
    _login(client, user.email, "a-secure-test-password")
    dashboard = client.get("/dashboard")
    history = client.get("/requests")
    assert _stat_values(dashboard) == ["2", "0", "1"]
    for response in (dashboard, history):
        assert response.status_code == 200
        assert b"RE1001" in response.data
        assert b"Test Collector" in response.data
    assert b"RE1002" in history.data
    for status_label in (
        b"Submitted",
        b"Accepted",
        b"Assigned",
        b"Pickup scheduled",
        b"Collected",
        b"Sent for recycling",
        b"Recycling completed",
        b"Rejected",
    ):
        assert status_label in history.data

    with app.app_context():
        first_request = db.session.get(CollectionRequest, first_id)
        assert first_request.status == "recycling_completed"
        assert first_request.assigned_to_id == collector.id
        updates = (
            RequestStatusHistory.query.filter_by(request_id=first_id)
            .order_by(RequestStatusHistory.id)
            .all()
        )
        assert [item.status for item in updates] == [
            "submitted",
            "accepted",
            "assigned",
            "pickup_scheduled",
            "collected",
            "sent_for_recycling",
            "recycling_completed",
        ]
        assert all(item.changed_at is not None for item in updates)


def test_collection_team_cli_creates_hashed_collector_account(app, monkeypatch):
    password_prompts = iter(("secure-collector-password", "secure-collector-password"))
    monkeypatch.setattr("getpass.getpass", lambda _prompt: next(password_prompts))
    result = app.test_cli_runner().invoke(
        args=[
            "create-collector",
            "--email",
            "cli-collector@example.com",
            "--name",
            "CLI Collector",
        ]
    )

    assert result.exit_code == 0, result.output
    with app.app_context():
        from app.models import User

        account = User.query.filter_by(email="cli-collector@example.com").one()
        assert account.is_collector
        assert account.password_hash != "secure-collector-password"
        assert account.check_password("secure-collector-password")
