from datetime import datetime
from sqlalchemy import CheckConstraint, UniqueConstraint, event
from sqlalchemy.orm.attributes import set_committed_value

from flask_login import UserMixin

from app import db


class User(UserMixin, db.Model):
    __table_args__ = (
        UniqueConstraint("email", name="uq_user_email"),
        CheckConstraint(
            "role IN ('user', 'admin', 'collector')",
            name="chk_user_role",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    requests = db.relationship(
        "CollectionRequest",
        back_populates="user",
        foreign_keys="CollectionRequest.user_id",
        cascade="all, delete-orphan",
    )
    assigned_requests = db.relationship(
        "CollectionRequest",
        back_populates="assigned_collector",
        foreign_keys="CollectionRequest.assigned_to_id",
    )
    status_updates = db.relationship(
        "RequestStatusHistory",
        back_populates="changed_by",
        foreign_keys="RequestStatusHistory.changed_by_user_id",
    )

    def set_password(self, password):
        from werkzeug.security import generate_password_hash

        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        from werkzeug.security import check_password_hash

        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def is_collector(self):
        return self.role == "collector"


class CollectionRequest(db.Model):
    __tablename__ = "collection_requests"
    __table_args__ = (
        UniqueConstraint("request_code", name="uq_collection_request_code"),
        CheckConstraint("quantity_kg > 0", name="chk_collection_request_quantity"),
        CheckConstraint(
            "status IN ('submitted', 'accepted', 'assigned', 'pickup_scheduled', "
            "'collected', 'sent_for_recycling', 'recycling_completed', 'rejected')",
            name="chk_collection_request_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(20), nullable=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_to_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "user.id",
            name="fk_collection_requests_assigned_to_user",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    category = db.Column(db.String(40), nullable=False)
    quantity_kg = db.Column(db.Numeric(8, 2), nullable=False)
    pickup_address = db.Column(db.String(500), nullable=False)
    notes = db.Column(db.String(1000), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="submitted", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )
    user = db.relationship(
        "User",
        back_populates="requests",
        foreign_keys=[user_id],
    )
    assigned_collector = db.relationship(
        "User",
        back_populates="assigned_requests",
        foreign_keys=[assigned_to_id],
    )
    status_history = db.relationship(
        "RequestStatusHistory",
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="RequestStatusHistory.changed_at, RequestStatusHistory.id",
    )


class RequestStatusHistory(db.Model):
    __tablename__ = "request_status_history"
    __table_args__ = (
        CheckConstraint(
            "status IN ('submitted', 'accepted', 'assigned', 'pickup_scheduled', "
            "'collected', 'sent_for_recycling', 'recycling_completed', 'rejected')",
            name="chk_request_status_history_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "collection_requests.id",
            name="fk_request_status_history_request",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )
    previous_status = db.Column(db.String(20), nullable=True)
    status = db.Column(db.String(20), nullable=False)
    changed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "user.id",
            name="fk_request_status_history_changed_by_user",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    note = db.Column(db.String(500), nullable=True)
    changed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    request = db.relationship("CollectionRequest", back_populates="status_history")
    changed_by = db.relationship(
        "User",
        back_populates="status_updates",
        foreign_keys=[changed_by_user_id],
    )


@event.listens_for(CollectionRequest, "after_insert")
def _assign_request_code(_mapper, connection, collection_request):
    request_code = f"RE{collection_request.id + 1000}"
    connection.execute(
        CollectionRequest.__table__.update()
        .where(CollectionRequest.__table__.c.id == collection_request.id)
        .values(request_code=request_code)
    )
    set_committed_value(collection_request, "request_code", request_code)
