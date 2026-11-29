from decimal import Decimal

from app import db
from app.models import CollectionRequest


def test_homepage_impact_uses_live_collection_request_data(client, app, user):
    with app.app_context():
        db.session.add_all(
            [
                CollectionRequest(
                    user_id=user.id,
                    category="computers",
                    quantity_kg=Decimal("1.25"),
                    pickup_address="1 Test Road",
                    status="submitted",
                ),
                CollectionRequest(
                    user_id=user.id,
                    category="phones",
                    quantity_kg=Decimal("4.50"),
                    pickup_address="2 Test Road",
                    status="sent_for_recycling",
                ),
                CollectionRequest(
                    user_id=user.id,
                    category="appliances",
                    quantity_kg=Decimal("2.50"),
                    pickup_address="3 Test Road",
                    status="recycling_completed",
                ),
                CollectionRequest(
                    user_id=user.id,
                    category="other",
                    quantity_kg=Decimal("100.00"),
                    pickup_address="4 Test Road",
                    status="rejected",
                ),
            ]
        )
        db.session.commit()

    response = client.get("/")

    assert response.status_code == 200
    assert b">4</strong>" in response.data
    assert b">7.0<small> kg</small>" in response.data
    assert b">1</strong>" in response.data
