import logging
import os

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from sqlalchemy.exc import SQLAlchemyError

from extentions import db
from models.booking import Booking
from models.bus import Bus
from models.driver import Driver
from models.operator import Operator
from models.payment import Payment
from models.trip import Trip
from models.user import User


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
logger = logging.getLogger(__name__)


def _require_admin():
    if not current_user.is_authenticated or current_user.role != "admin":
        abort(403)


@admin_bp.get("/")
@login_required
def dashboard():
    _require_admin()
    metrics = {
        "users": db.session.scalar(db.select(func.count(User.id))) or 0,
        "operators": db.session.scalar(db.select(func.count(Operator.id))) or 0,
        "active_operators": db.session.scalar(
            db.select(func.count(Operator.id))
            .join(Operator.user)
            .where(
                User.is_active.is_(True),
                Operator.approval_status == "approved",
            )
        ) or 0,
        "pending_operators": db.session.scalar(
            db.select(func.count(Operator.id)).where(
                Operator.approval_status == "pending"
            )
        ) or 0,
        "pending_drivers": db.session.scalar(
            db.select(func.count(Driver.id)).where(Driver.review_status == "pending")
        ) or 0,
        "buses": db.session.scalar(db.select(func.count(Bus.id))) or 0,
        "trips": db.session.scalar(db.select(func.count(Trip.id))) or 0,
        "bookings": db.session.scalar(db.select(func.count(Booking.id))) or 0,
        "paid_volume": db.session.scalar(
            db.select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "paid",
                or_(
                    Payment.provider_result_code.is_(None),
                    Payment.provider_result_code != "DEMO",
                ),
            )
        ) or 0,
    }
    operators = (
        Operator.query.join(Operator.user)
        .filter(Operator.approval_status == "approved")
        .order_by(Operator.company_name.asc())
        .limit(100)
        .all()
    )
    pending_operators = (
        Operator.query.filter_by(approval_status="pending")
        .order_by(Operator.id.asc())
        .limit(100)
        .all()
    )
    pending_drivers = (
        Driver.query.filter_by(review_status="pending")
        .order_by(Driver.id.asc())
        .limit(100)
        .all()
    )
    pending_operator_licenses = (
        Operator.query.filter_by(license_review_status="pending")
        .order_by(Operator.id.asc())
        .limit(100)
        .all()
    )
    accounts = (
        User.query.order_by(User.created_at.desc())
        .limit(50)
        .all()
    )
    recent_bookings = (
        Booking.query.order_by(Booking.created_at.desc())
        .limit(12)
        .all()
    )
    return render_template(
        "admin/dashboard.html",
        metrics=metrics,
        operators=operators,
        pending_operators=pending_operators,
        pending_drivers=pending_drivers,
        pending_operator_licenses=pending_operator_licenses,
        accounts=accounts,
        recent_bookings=recent_bookings,
    )


@admin_bp.post("/accounts/<int:user_id>/toggle")
@login_required
def toggle_account(user_id):
    _require_admin()
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot suspend your own administrator account.", "danger")
    elif user.role == "admin":
        flash("Administrator accounts cannot be suspended from this screen.", "danger")
    elif (
        user.role == "operator"
        and user.operator is not None
        and user.operator.approval_status == "pending"
    ):
        flash("Review this operator application before changing account access.", "warning")
    else:
        user.is_active = not user.is_active
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            logger.exception("Could not change active state for account %s", user.id)
            flash("Account status could not be changed.", "danger")
        else:
            logger.info(
                "Administrator %s changed account %s active state to %s",
                current_user.id,
                user.id,
                user.is_active,
            )
            flash(
                f"Account for {user.username} {'activated' if user.is_active else 'suspended'}.",
                "success",
            )
    return redirect(url_for("admin.dashboard") + "#accounts")


@admin_bp.post("/operators/<int:operator_id>/approve")
@login_required
def approve_operator(operator_id):
    _require_admin()
    operator = db.session.get(Operator, operator_id)
    if operator is None:
        abort(404)
    if operator.approval_status != "pending":
        flash("This operator application is no longer pending review.", "warning")
        return redirect(url_for("admin.dashboard") + "#operator-applications")
    if (
        operator.license_review_status != "approved"
        or not operator.license_document_filename
    ):
        flash("Review and approve the operator licence document before approving this application.", "warning")
        return redirect(url_for("admin.dashboard") + "#operator-licenses")

    operator.approval_status = "approved"
    operator.user.is_active = True
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not approve operator application %s", operator.id)
        flash("The operator application could not be approved.", "danger")
    else:
        logger.info(
            "Administrator %s approved operator account %s",
            current_user.id,
            operator.user_id,
        )
        flash(f"{operator.company_name} has been approved as an operator.", "success")
    return redirect(url_for("admin.dashboard") + "#operator-applications")


@admin_bp.get("/operator-licenses/<int:operator_id>")
@login_required
def operator_license(operator_id):
    _require_admin()
    operator = db.session.get(Operator, operator_id)
    if operator is None or not operator.license_document_filename:
        abort(404)
    return send_from_directory(
        current_app.config["PRIVATE_UPLOAD_FOLDER"],
        operator.license_document_filename,
        as_attachment=True,
        download_name="operator-license" + os.path.splitext(operator.license_document_filename)[1],
    )


@admin_bp.post("/operators/<int:operator_id>/license-review")
@login_required
def review_operator_license(operator_id):
    _require_admin()
    operator = db.session.get(Operator, operator_id)
    if operator is None:
        abort(404)
    decision = request.form.get("decision")
    if (
        decision not in {"approved", "rejected"}
        or not operator.license_document_filename
        or operator.license_review_status != "pending"
    ):
        flash("This operator licence is not awaiting review.", "warning")
        return redirect(url_for("admin.dashboard") + "#operator-licenses")

    operator.license_review_status = decision
    if decision == "rejected":
        operator.approval_status = "rejected"
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not review operator licence %s", operator.id)
        flash("Operator licence review could not be saved.", "danger")
    else:
        logger.info(
            "Administrator %s marked operator %s licence %s",
            current_user.id,
            operator.id,
            decision,
        )
        flash(f"Operator licence marked {decision}.", "success")
    return redirect(url_for("admin.dashboard") + "#operator-licenses")


@admin_bp.get("/driver-licenses/<int:driver_id>")
@login_required
def driver_license(driver_id):
    _require_admin()
    driver = db.session.get(Driver, driver_id)
    if driver is None:
        abort(404)
    return send_from_directory(
        current_app.config["PRIVATE_UPLOAD_FOLDER"],
        driver.license_document_filename,
        as_attachment=True,
        download_name="driver-license" + os.path.splitext(driver.license_document_filename)[1],
    )


@admin_bp.post("/drivers/<int:driver_id>/license-review")
@login_required
def review_driver_license(driver_id):
    _require_admin()
    driver = db.session.get(Driver, driver_id)
    if driver is None:
        abort(404)
    decision = request.form.get("decision")
    if decision not in {"approved", "rejected"} or driver.review_status != "pending":
        flash("This driver licence is not awaiting review.", "warning")
        return redirect(url_for("admin.dashboard") + "#driver-licenses")
    driver.review_status = decision
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not review driver licence %s", driver.id)
        flash("Driver licence review could not be saved.", "danger")
    else:
        logger.info(
            "Administrator %s marked driver %s licence %s",
            current_user.id,
            driver.id,
            decision,
        )
        flash(f"Driver licence marked {decision}.", "success")
    return redirect(url_for("admin.dashboard") + "#driver-licenses")


@admin_bp.get("/settings")
@login_required
def settings():
    _require_admin()
    mpesa_ready = all(
        current_app.config.get(key)
        for key in (
            "MPESA_CONSUMER_KEY",
            "MPESA_CONSUMER_SECRET",
            "MPESA_SHORTCODE",
            "MPESA_PASSKEY",
            "MPESA_CALLBACK_URL",
        )
    )
    email_ready = bool(
        current_app.config.get("MAIL_SERVER")
        and current_app.config.get("MAIL_DEFAULT_SENDER")
    )
    return render_template(
        "admin/settings.html",
        mpesa_ready=mpesa_ready,
        email_ready=email_ready,
    )
