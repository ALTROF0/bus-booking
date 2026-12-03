from datetime import datetime, timezone
from decimal import Decimal
import logging
import os
import smtplib
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError

from extentions import db
from models.booking import Booking
from models.notification import Notification
from models.payment import Payment
from models.route_stop import RouteStop
from models.seat_availability import SeatAvailability
from models.ticket import Ticket
from models.trip import Trip
from services.email import EmailConfigurationError, send_booking_confirmation
from services.mpesa import (
    MpesaConfigurationError,
    MpesaProviderError,
    MpesaUncertainError,
    initiate_stk_push,
    validate_stk_request,
)
from services.private_uploads import save_private_upload


booking_bp = Blueprint("booking", __name__, url_prefix="/bookings")
logger = logging.getLogger(__name__)


def mpesa_demo_enabled():
    return current_app.config.get("DEBUG") is True and current_app.config.get(
        "MPESA_DEMO_MODE"
    ) is True


def _send_confirmation_email(booking):
    try:
        send_booking_confirmation(booking)
    except (EmailConfigurationError, OSError, smtplib.SMTPException):
        logger.exception(
            "Booking %s is confirmed, but its confirmation email could not be sent",
            booking.booking_reference,
        )
        return False
    return True


@booking_bp.route("/")
@login_required
def history():
    passenger = current_user.passenger
    if passenger is None:
        abort(403)

    bookings = Booking.query.filter_by(passenger_id=passenger.id).order_by(Booking.created_at.desc()).all()
    return render_template("bookings/history.html", bookings=bookings)


@booking_bp.route("/new/<int:trip_id>", methods=["GET", "POST"])
@login_required
def create(trip_id):
    trip = db.session.get(Trip, trip_id)
    if trip is None:
        abort(404)

    passenger = current_user.passenger
    if passenger is None:
        abort(403)
    trip_is_bookable = db.session.scalar(
        db.select(Trip.id).where(
            Trip.id == trip.id,
            Trip.status == "scheduled",
            Trip.departure_time > datetime.now(timezone.utc),
        )
    )
    if trip_is_bookable is None:
        flash("This trip is no longer available for booking.", "danger")
        return redirect(url_for("main.trip_detail", trip_id=trip.id))

    available_seats = (
        SeatAvailability.query
        .filter_by(trip_id=trip.id, status="available")
        .join(SeatAvailability.seat)
        .filter_by(is_active=True)
        .all()
    )
    route_stops = trip.route.stops

    if request.method == "POST":
        try:
            seat_availability_id = int(request.form.get("seat_availability_id", "0"))
        except (TypeError, ValueError):
            seat_availability_id = 0

        availability = db.session.get(SeatAvailability, seat_availability_id)
        try:
            pickup_stop_id = int(request.form.get("pickup_stop_id", "0")) or None
            dropoff_stop_id = int(request.form.get("dropoff_stop_id", "0")) or None
        except (TypeError, ValueError):
            pickup_stop_id = dropoff_stop_id = None
        pickup_stop = db.session.get(RouteStop, pickup_stop_id) if pickup_stop_id else None
        dropoff_stop = db.session.get(RouteStop, dropoff_stop_id) if dropoff_stop_id else None
        if (
            availability is None
            or availability.trip_id != trip.id
            or availability.status != "available"
            or not availability.seat.is_active
        ):
            flash("That seat is no longer available.", "danger")
        elif route_stops and (
            pickup_stop is None
            or dropoff_stop is None
            or pickup_stop.route_id != trip.route_id
            or dropoff_stop.route_id != trip.route_id
            or pickup_stop.sequence >= dropoff_stop.sequence
        ):
            flash("Choose a saved pickup and a later drop-off stop on this route.", "danger")
        else:
            try:
                reserve_result = db.session.execute(
                    update(SeatAvailability)
                    .where(
                        SeatAvailability.id == availability.id,
                        SeatAvailability.status == "available",
                    )
                    .values(status="reserved")
                )
                if reserve_result.rowcount != 1:
                    db.session.rollback()
                    flash("That seat was just reserved by someone else. Choose another seat.", "danger")
                    return redirect(url_for("booking.create", trip_id=trip.id))

                operator = trip.bus.operator
                booking = Booking(
                    passenger=passenger,
                    trip=trip,
                    seat=availability.seat,
                    total_amount=Decimal(str(trip.price)),
                    status="pending_payment",
                    pickup_stop=pickup_stop,
                    dropoff_stop=dropoff_stop,
                )
                payment = Payment(
                    booking=booking,
                    amount=Decimal(str(trip.price)),
                    method="manual",
                    status="pending",
                )
                ticket = Ticket(booking=booking, status="pending")
                operator_notification = Notification(
                    user_id=operator.user_id,
                    booking=booking,
                    title="New passenger booking",
                    message=(
                        f"{passenger.full_name} booked seat {availability.seat.seat_number} "
                        f"for {trip.route.origin} to {trip.route.destination}. "
                        "Payment is awaiting review."
                    ),
                )

                db.session.add_all(
                    [booking, payment, ticket, operator_notification]
                )
                db.session.commit()
            except ValueError as exc:
                db.session.rollback()
                flash(str(exc), "danger")
            except SQLAlchemyError:
                logger.exception("Could not create booking for trip %s", trip.id)
                db.session.rollback()
                flash("The booking could not be completed.", "danger")
            else:
                flash("Your seat is reserved. Follow the operator's payment instructions and submit your transaction reference.", "success")
                return redirect(url_for("booking.detail", booking_id=booking.id))

    return render_template(
        "bookings/create.html",
        trip=trip,
        available_seats=available_seats,
        route_stops=route_stops,
    )


@booking_bp.route("/<int:booking_id>/pay/manual", methods=["POST"])
@login_required
def submit_manual_payment(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)
    passenger = current_user.passenger
    if passenger is None or booking.passenger_id != passenger.id:
        abort(403)

    payment = booking.payment
    if (
        payment is None
        or payment.method != "manual"
        or payment.status not in {"pending", "rejected"}
        or booking.status != "pending_payment"
    ):
        flash("This booking is not currently accepting a manual payment submission.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    reference = request.form.get("transaction_reference", "").strip().upper()
    if not 4 <= len(reference) <= 100 or any(char.isspace() for char in reference):
        flash("Enter a transaction reference between 4 and 100 characters with no spaces.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    duplicate = Payment.query.filter(
        Payment.transaction_reference == reference,
        Payment.id != payment.id,
    ).first()
    if duplicate:
        flash("That transaction reference is already linked to another payment.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    upload = request.files.get("payment_proof")
    new_proof_filename = None
    old_proof_filename = payment.proof_filename
    try:
        if upload and upload.filename:
            new_proof_filename = save_private_upload(upload)
        payment.transaction_reference = reference
        payment.proof_filename = new_proof_filename
        payment.operator_note = None
        payment.status = "submitted"
        db.session.commit()
    except ValueError as error:
        flash(str(error), "danger")
    except SQLAlchemyError:
        db.session.rollback()
        if new_proof_filename:
            try:
                os.remove(
                    os.path.join(
                        current_app.config["PRIVATE_UPLOAD_FOLDER"],
                        new_proof_filename,
                    )
                )
            except OSError:
                logger.exception("Could not remove unlinked payment proof")
        logger.exception("Could not save manual payment for booking %s", booking.id)
        flash("Your payment submission could not be saved.", "danger")
    else:
        if old_proof_filename and old_proof_filename != new_proof_filename:
            try:
                os.remove(
                    os.path.join(
                        current_app.config["PRIVATE_UPLOAD_FOLDER"],
                        old_proof_filename,
                    )
                )
            except FileNotFoundError:
                pass
            except OSError:
                logger.exception("Could not remove replaced payment proof")
        flash("Payment reference submitted. The operator will review it before issuing your ticket.", "success")
    return redirect(url_for("booking.detail", booking_id=booking.id))


@booking_bp.route("/<int:booking_id>/pay/demo", methods=["POST"])
@login_required
def pay_demo(booking_id):
    if not mpesa_demo_enabled():
        abort(404)

    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    passenger = current_user.passenger
    if passenger is None or booking.passenger_id != passenger.id:
        abort(403)

    payment = booking.payment
    if (
        payment is None
        or payment.method != "mpesa"
        or payment.status != "pending"
        or booking.status != "pending_payment"
    ):
        flash("This booking is not eligible for a simulated payment.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    try:
        claim = db.session.execute(
            update(Payment)
            .where(
                Payment.id == payment.id,
                Payment.status == "pending",
            )
            .values(status="initiating")
        )
        if claim.rowcount != 1:
            db.session.rollback()
            flash("A payment request is already being processed for this booking.", "warning")
            return redirect(url_for("booking.detail", booking_id=booking.id))
        db.session.commit()
        db.session.refresh(payment)

        payment.mark_paid(f"DEMO-{uuid4().hex[:16].upper()}")
        payment.provider_result_code = "DEMO"
        payment.provider_result_description = "Development simulation; no M-Pesa charge was made."
        booking.status = "confirmed"
        if booking.ticket is not None:
            booking.ticket.status = "issued"
            booking.ticket.issued_at = datetime.now(timezone.utc)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not complete demo payment for booking %s", booking.id)
        flash("The simulated payment could not be completed.", "danger")
    else:
        if _send_confirmation_email(booking):
            flash(
                "Demo payment complete. No M-Pesa charge was made; a booking confirmation email was sent.",
                "success",
            )
        else:
            flash(
                "Demo payment complete. No M-Pesa charge was made, but the confirmation email could not be sent. Check SMTP settings.",
                "warning",
            )

    return redirect(url_for("booking.detail", booking_id=booking.id))


@booking_bp.route("/<int:booking_id>/pay", methods=["POST"])
@login_required
def pay(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    passenger = current_user.passenger
    if passenger is None or booking.passenger_id != passenger.id:
        abort(403)

    payment = booking.payment
    if payment is None or payment.method != "mpesa":
        flash("This booking has no M-Pesa payment record.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    if payment.status == "initiated":
        flash("An M-Pesa prompt has already been sent. Complete it on your phone.", "info")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    if payment.status != "pending" or booking.status != "pending_payment":
        flash("This booking is not currently eligible for M-Pesa payment.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    phone_number = request.form.get("phone_number", "").strip()
    try:
        _, phone_number, _ = validate_stk_request(payment, phone_number)
    except MpesaConfigurationError as error:
        flash(str(error), "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    try:
        initiation_claim = db.session.execute(
            update(Payment)
            .where(
                Payment.id == payment.id,
                Payment.status == "pending",
            )
            .values(
                phone_number=phone_number,
                status="initiating",
            )
        )
        if initiation_claim.rowcount != 1:
            db.session.rollback()
            flash("A payment request is already being processed for this booking.", "warning")
            return redirect(url_for("booking.detail", booking_id=booking.id))
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not save M-Pesa initiation state for booking %s", booking.id)
        flash("Payment could not be started. Please try again.", "danger")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    db.session.refresh(payment)

    try:
        result = initiate_stk_push(payment, phone_number)
    except MpesaProviderError as error:
        payment.status = "pending"
        payment.provider_result_description = str(error)[:255]
        db.session.commit()
        flash(f"M-Pesa did not start the payment: {error}", "danger")
    except MpesaUncertainError as error:
        payment.status = "request_unknown"
        payment.provider_result_description = str(error)[:255]
        db.session.commit()
        flash(
            "We could not confirm whether M-Pesa received the request. "
            "Do not retry yet; check your phone and contact support if needed.",
            "warning",
        )
    else:
        payment.provider_checkout_id = result["checkout_request_id"]
        payment.provider_merchant_request_id = result["merchant_request_id"]
        payment.status = "initiated"
        payment.provider_result_description = result["customer_message"][:255]
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            logger.exception("Could not save M-Pesa checkout ID for booking %s", booking.id)
            flash(
                "M-Pesa may have sent a prompt, but this app could not save its reference. "
                "Do not pay again; contact support.",
                "danger",
            )
            return redirect(url_for("booking.detail", booking_id=booking.id))
        flash(result["customer_message"], "success")

    return redirect(url_for("booking.detail", booking_id=booking.id))


@booking_bp.route("/<int:booking_id>")
@login_required
def detail(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    passenger = current_user.passenger
    if passenger is None or booking.passenger_id != passenger.id:
        abort(403)

    return render_template(
        "bookings/detail.html",
        booking=booking,
        mpesa_demo_enabled=mpesa_demo_enabled(),
    )


@booking_bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    passenger = current_user.passenger
    if passenger is None or booking.passenger_id != passenger.id:
        abort(403)

    if booking.status == "cancelled":
        flash("This booking has already been cancelled.", "info")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    if booking.payment and booking.payment.status == "paid":
        flash("This booking is paid. Contact the operator to arrange a refund before cancellation.", "warning")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    if booking.payment and booking.payment.status == "submitted":
        flash("Your external payment is awaiting operator review. Contact the operator before cancelling.", "warning")
        return redirect(url_for("booking.detail", booking_id=booking.id))
    if booking.payment and booking.payment.status in {"initiating", "initiated", "request_unknown"}:
        flash("This M-Pesa request is still being resolved. Contact support before cancelling.", "warning")
        return redirect(url_for("booking.detail", booking_id=booking.id))

    try:
        booking.status = "cancelled"
        availability = SeatAvailability.query.filter_by(
            trip_id=booking.trip_id,
            seat_id=booking.seat_id,
        ).first()
        if availability is not None:
            availability.status = "available"

        if booking.payment is not None:
            booking.payment.status = (
                "refund_pending" if booking.payment.status == "paid" else "cancelled"
            )
        if booking.ticket is not None:
            booking.ticket.status = "cancelled"

        db.session.commit()
    except SQLAlchemyError:
        logger.exception("Could not cancel booking %s", booking.id)
        db.session.rollback()
        flash("The booking could not be cancelled.", "danger")
    else:
        flash("Booking cancelled.", "info")

    return redirect(url_for("booking.detail", booking_id=booking.id))
