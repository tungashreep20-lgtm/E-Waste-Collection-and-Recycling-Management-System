from app import db
from app.models import CollectionRequest


def _login(client, email="user@example.com", password="a-secure-test-password"):
    return client.post("/login", data={"email": email, "password": password})


def test_user_can_submit_and_view_request(client, user):
    _login(client)
    response = client.post(
        "/requests/new",
        data={
            "category": "computers",
            "quantity_kg": "12.50",
            "pickup_address": "42 Green Street",
            "notes": "Please call before pickup.",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Request ID: RE1001" in response.data
    assert b"Submitted" in response.data
    assert b"12.50 kg" in response.data
    dashboard = client.get("/dashboard")
    assert b"RE1001" in dashboard.data


def test_request_codes_are_unique_across_users(client, app, user):
    from app.models import User

    _login(client)
    first_response = client.post(
        "/requests/new",
        data={
            "category": "computers",
            "quantity_kg": "1",
            "pickup_address": "42 Green Street",
        },
        follow_redirects=True,
    )

    with app.app_context():
        other = User(name="Other", email="other@example.com")
        other.set_password("another-secure-password")
        db.session.add(other)
        db.session.commit()

    _login(client, "other@example.com", "another-secure-password")
    second_response = client.post(
        "/requests/new",
        data={
            "category": "phones",
            "quantity_kg": "2",
            "pickup_address": "8 Cedar Road",
        },
        follow_redirects=True,
    )

    assert b"RE1001" in first_response.data
    assert b"RE1002" in second_response.data
    with app.app_context():
        codes = [
            item.request_code
            for item in CollectionRequest.query.order_by(CollectionRequest.id).all()
        ]
        assert codes == ["RE1001", "RE1002"]


def test_request_validation_and_authentication(client, user):
    response = client.get("/requests/new")
    assert response.status_code == 302
    _login(client)
    response = client.post(
        "/requests/new",
        data={
            "category": "computers",
            "quantity_kg": "0",
            "pickup_address": "",
            "notes": "",
        },
    )
    assert response.data.count(b"This field is required.") >= 2


def test_user_cannot_access_another_users_request_history(client, app, user):
    from app.models import User

    with app.app_context():
        other = User(name="Other", email="other@example.com")
        other.set_password("another-secure-password")
        db.session.add(other)
        db.session.flush()
        db.session.add(
            CollectionRequest(
                user_id=other.id,
                category="phones",
                quantity_kg=1,
                pickup_address="Private address",
            )
        )
        db.session.commit()
    _login(client)
    response = client.get("/requests")
    assert b"Private address" not in response.data
