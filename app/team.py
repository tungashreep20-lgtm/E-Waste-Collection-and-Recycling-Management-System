from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from app.forms import StatusForm
from app.models import CollectionRequest
from app.workflow import (
    COLLECTION_TEAM_TRANSITIONS,
    STATUS_LABELS,
    record_status_update,
)

team_bp = Blueprint("team", __name__)


def collection_team_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_collector:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@team_bp.route("/")
@collection_team_required
def dashboard():
    assigned_count = (
        db.session.query(func.count(CollectionRequest.id))
        .filter(
            CollectionRequest.assigned_to_id == current_user.id,
            CollectionRequest.status.in_(
                ("assigned", "pickup_scheduled", "collected", "sent_for_recycling")
            ),
        )
        .scalar()
    )
    completed_count = (
        db.session.query(func.count(CollectionRequest.id))
        .filter_by(
            assigned_to_id=current_user.id,
            status="recycling_completed",
        )
        .scalar()
    )
    requests = (
        CollectionRequest.query.filter_by(assigned_to_id=current_user.id)
        .order_by(CollectionRequest.created_at.desc())
        .all()
    )
    status_forms = {}
    for collection_request in requests:
        transitions = COLLECTION_TEAM_TRANSITIONS.get(collection_request.status, ())
        if transitions:
            form = StatusForm()
            form.status.choices = [
                (status, STATUS_LABELS[status]) for status in transitions
            ]
            status_forms[collection_request.id] = form

    return render_template(
        "team_dashboard.html",
        requests=requests,
        stats={"assigned": assigned_count, "completed": completed_count},
        status_forms=status_forms,
    )


@team_bp.route("/requests/<int:request_id>/status", methods=["POST"])
@collection_team_required
def update_status(request_id):
    collection_request = CollectionRequest.query.filter_by(
        id=request_id,
        assigned_to_id=current_user.id,
    ).first_or_404()
    transitions = COLLECTION_TEAM_TRANSITIONS.get(collection_request.status, ())
    form = StatusForm()
    form.status.choices = [(status, STATUS_LABELS[status]) for status in transitions]
    if not form.validate_on_submit():
        flash("The status update was invalid. Please try again.", "error")
        return redirect(url_for("team.dashboard"))

    record_status_update(collection_request, form.status.data, current_user)
    db.session.commit()
    flash(f"Request {collection_request.request_code} status updated.", "success")
    return redirect(url_for("team.dashboard"))
