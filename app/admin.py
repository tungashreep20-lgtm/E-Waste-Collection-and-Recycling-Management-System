from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload

from app import db
from app.forms import CollectorAssignmentForm, DecisionForm, StatusForm
from app.models import CollectionRequest, RequestStatusHistory, User
from app.workflow import ADMIN_TRANSITIONS, STATUS_LABELS, record_status_update

admin_bp = Blueprint("admin", __name__)


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@admin_bp.route("/")
@admin_required
def dashboard():
    selected_status = request.args.get("status", "")
    if selected_status and selected_status not in STATUS_LABELS:
        abort(400)

    requests_query = CollectionRequest.query.options(
        joinedload(CollectionRequest.user),
        joinedload(CollectionRequest.assigned_collector),
        selectinload(CollectionRequest.status_history).joinedload(
            RequestStatusHistory.changed_by
        ),
    )
    if selected_status:
        requests_query = requests_query.filter_by(status=selected_status)
    requests = requests_query.order_by(CollectionRequest.created_at.desc()).all()

    status_counts = dict(
        db.session.query(CollectionRequest.status, func.count(CollectionRequest.id))
        .group_by(CollectionRequest.status)
        .all()
    )
    stats = {
        "total": sum(status_counts.values()),
        "pending": status_counts.get("submitted", 0),
        "accepted": status_counts.get("accepted", 0),
        "rejected": status_counts.get("rejected", 0),
        "completed": status_counts.get("recycling_completed", 0),
    }

    collectors = User.query.filter_by(role="collector").order_by(User.name).all()
    collector_choices = [(collector.id, collector.name) for collector in collectors]
    decision_forms = {}
    assignment_forms = {}
    status_forms = {}
    for collection_request in requests:
        decision_forms[collection_request.id] = DecisionForm()

        assignment_form = CollectorAssignmentForm()
        assignment_form.collector_id.choices = collector_choices
        assignment_forms[collection_request.id] = assignment_form

        transitions = ADMIN_TRANSITIONS.get(collection_request.status, ())
        if transitions:
            status_form = StatusForm()
            status_form.status.choices = [
                (status, STATUS_LABELS[status]) for status in transitions
            ]
            status_forms[collection_request.id] = status_form

    return render_template(
        "admin_dashboard.html",
        requests=requests,
        stats=stats,
        selected_status=selected_status,
        collectors=collectors,
        decision_forms=decision_forms,
        assignment_forms=assignment_forms,
        status_forms=status_forms,
    )


@admin_bp.route("/requests/<int:request_id>/decision", methods=["POST"])
@admin_required
def decide_request(request_id):
    collection_request = db.session.get(CollectionRequest, request_id)
    if collection_request is None:
        abort(404)
    form = DecisionForm()
    if not form.validate_on_submit():
        flash("The request decision was invalid. Please try again.", "error")
        return redirect(url_for("admin.dashboard"))
    decision = request.form.get("decision")
    if collection_request.status != "submitted" or decision not in {
        "accepted",
        "rejected",
    }:
        flash("That request decision is not allowed.", "error")
        return redirect(url_for("admin.dashboard"))

    record_status_update(collection_request, decision, current_user)
    db.session.commit()
    flash(f"Request {collection_request.request_code} was {decision}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/requests/<int:request_id>/assign", methods=["POST"])
@admin_required
def assign_request(request_id):
    collection_request = db.session.get(CollectionRequest, request_id)
    if collection_request is None:
        abort(404)

    collectors = User.query.filter_by(role="collector").order_by(User.name).all()
    form = CollectorAssignmentForm()
    form.collector_id.choices = [(collector.id, collector.name) for collector in collectors]
    if not form.validate_on_submit():
        flash("The collection team assignment was invalid. Please try again.", "error")
        return redirect(url_for("admin.dashboard"))
    if collection_request.status != "accepted":
        flash("Only accepted requests can be assigned.", "error")
        return redirect(url_for("admin.dashboard"))

    collector = db.session.get(User, form.collector_id.data)
    if collector is None or not collector.is_collector:
        flash("Choose a valid collection team member.", "error")
        return redirect(url_for("admin.dashboard"))

    collection_request.assigned_collector = collector
    record_status_update(collection_request, "assigned", current_user)
    db.session.commit()
    flash(f"Request {collection_request.request_code} was assigned.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/requests/<int:request_id>/status", methods=["POST"])
@admin_required
def update_status(request_id):
    collection_request = db.session.get(CollectionRequest, request_id)
    if collection_request is None:
        abort(404)

    transitions = ADMIN_TRANSITIONS.get(collection_request.status, ())
    form = StatusForm()
    form.status.choices = [(status, STATUS_LABELS[status]) for status in transitions]
    if not form.validate_on_submit():
        flash("The status update was invalid. Please try again.", "error")
        return redirect(url_for("admin.dashboard"))

    record_status_update(collection_request, form.status.data, current_user)
    db.session.commit()
    flash(f"Request {collection_request.request_code} status updated.", "success")
    return redirect(url_for("admin.dashboard"))
