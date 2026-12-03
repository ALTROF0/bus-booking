from datetime import datetime, timezone
import logging

from flask import Blueprint, abort, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError

from extentions import db
from models.notification import Notification


notifications_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/notifications",
)
logger = logging.getLogger(__name__)


@notifications_bp.get("/")
@login_required
def index():
    notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .all()
    )
    unread_count = sum(notification.read_at is None for notification in notifications)
    return render_template(
        "notifications/index.html",
        notifications=notifications,
        unread_count=unread_count,
    )


@notifications_bp.post("/<int:notification_id>/read")
@login_required
def mark_read(notification_id):
    notification = Notification.query.filter_by(
        id=notification_id,
        user_id=current_user.id,
    ).first_or_404()
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            logger.exception(
                "Could not mark notification %s as read for user %s",
                notification_id,
                current_user.id,
            )
            abort(500)
    return redirect(url_for("notifications.index"))


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    try:
        db.session.execute(
            update(Notification)
            .where(
                Notification.user_id == current_user.id,
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.now(timezone.utc))
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not mark notifications as read for user %s", current_user.id)
        abort(500)
    return redirect(url_for("notifications.index"))
