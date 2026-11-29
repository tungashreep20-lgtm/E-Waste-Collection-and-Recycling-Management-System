STATUS_LABELS = {
    "submitted": "Submitted",
    "accepted": "Accepted",
    "assigned": "Assigned",
    "pickup_scheduled": "Pickup scheduled",
    "collected": "Collected",
    "sent_for_recycling": "Sent for recycling",
    "recycling_completed": "Recycling completed",
    "rejected": "Rejected",
}

WORKFLOW_STATUSES = (
    "submitted",
    "accepted",
    "assigned",
    "pickup_scheduled",
    "collected",
    "sent_for_recycling",
    "recycling_completed",
    "rejected",
)

ADMIN_TRANSITIONS = {
    "assigned": ("pickup_scheduled",),
    "pickup_scheduled": ("collected",),
    "collected": ("sent_for_recycling",),
    "sent_for_recycling": ("recycling_completed",),
}

COLLECTION_TEAM_TRANSITIONS = {
    "assigned": ("pickup_scheduled",),
    "pickup_scheduled": ("collected",),
    "collected": ("sent_for_recycling",),
    "sent_for_recycling": ("recycling_completed",),
}


def dashboard_endpoint_for(user):
    if user.is_admin:
        return "admin.dashboard"
    if user.is_collector:
        return "team.dashboard"
    return "main.dashboard"


def record_status_update(collection_request, status, changed_by, note=None):
    from app import db
    from app.models import RequestStatusHistory

    previous_status = (
        collection_request.status if collection_request.id is not None else None
    )
    collection_request.status = status
    db.session.add(
        RequestStatusHistory(
            request=collection_request,
            previous_status=previous_status,
            status=status,
            changed_by=changed_by,
            note=note,
        )
    )
