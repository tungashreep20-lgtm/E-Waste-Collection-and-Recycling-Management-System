from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, func
from sqlalchemy.orm import joinedload, selectinload

from app import db
from app.forms import CollectionRequestForm
from app.models import CollectionRequest, RequestStatusHistory
from app.workflow import dashboard_endpoint_for, record_status_update

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for(dashboard_endpoint_for(current_user)))
    request_count, recovery_weight, completed_count = (
        db.session.query(
            func.count(CollectionRequest.id),
            func.coalesce(
                func.sum(
                    case(
                        (
                            CollectionRequest.status.in_(
                                ("collected", "sent_for_recycling", "recycling_completed")
                            ),
                            CollectionRequest.quantity_kg,
                        ),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    case(
                        (CollectionRequest.status == "recycling_completed", 1),
                        else_=0,
                    )
                ),
                0,
            ),
        ).one()
    )
    impact = {
        "request_count": request_count,
        "recovery_weight": format(recovery_weight, ",.1f"),
        "completed_count": completed_count,
    }
    return render_template("index.html", impact=impact)


@main_bp.route("/dashboard")
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))
    if current_user.is_collector:
        return redirect(url_for("team.dashboard"))
    requests = (
        CollectionRequest.query.filter_by(user_id=current_user.id)
        .options(
            joinedload(CollectionRequest.assigned_collector),
            selectinload(CollectionRequest.status_history).joinedload(
                RequestStatusHistory.changed_by
            ),
        )
        .order_by(CollectionRequest.created_at.desc())
        .limit(5)
        .all()
    )
    status_counts = dict(
        db.session.query(CollectionRequest.status, func.count(CollectionRequest.id))
        .filter_by(user_id=current_user.id)
        .group_by(CollectionRequest.status)
        .all()
    )
    stats = {
        "total": sum(status_counts.values()),
        "active": sum(
            status_counts.get(status, 0)
            for status in (
                "submitted",
                "accepted",
                "assigned",
                "pickup_scheduled",
                "collected",
                "sent_for_recycling",
            )
        ),
        "completed": status_counts.get("recycling_completed", 0),
    }
    return render_template("dashboard.html", requests=requests, stats=stats)


@main_bp.route("/requests/new", methods=["GET", "POST"])
@login_required
def new_request():
    if current_user.is_admin or current_user.is_collector:
        abort(403)
    form = CollectionRequestForm()
    if form.validate_on_submit():
        collection_request = CollectionRequest(
            user_id=current_user.id,
            category=form.category.data,
            quantity_kg=form.quantity_kg.data,
            pickup_address=form.pickup_address.data.strip(),
            notes=(form.notes.data or "").strip(),
        )
        db.session.add(collection_request)
        record_status_update(collection_request, "submitted", current_user)
        db.session.commit()
        flash("Your collection request has been submitted.", "success")
        return redirect(url_for("main.history"))
    return render_template("request_form.html", form=form)


@main_bp.route("/requests")
@login_required
def history():
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))
    if current_user.is_collector:
        return redirect(url_for("team.dashboard"))
    requests = (
        CollectionRequest.query.filter_by(user_id=current_user.id)
        .options(
            joinedload(CollectionRequest.assigned_collector),
            selectinload(CollectionRequest.status_history).joinedload(
                RequestStatusHistory.changed_by
            ),
        )
        .order_by(CollectionRequest.created_at.desc())
        .all()
    )
    return render_template("history.html", requests=requests)
