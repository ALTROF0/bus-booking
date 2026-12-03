import logging
import json
import math
import os
import smtplib
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required, logout_user
from sqlalchemy import func, update
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.datastructures import FileStorage

from extentions import db
from models.booking import Booking
from models.bus import Bus
from models.driver import Driver
from models.operator import Operator
from models.payment import Payment
from models.route import Route
from models.route_stop import RouteStop
from models.seat import Seat
from models.seat_availability import SeatAvailability
from models.trip import Trip
from models.trip_location import TripLocation
from models.user import User
from models.notification import Notification
from services.email import EmailConfigurationError, send_booking_confirmation
from services.kenyan_places import KENYAN_PLACE_NAMES, KENYAN_PLACES
from services.private_uploads import save_private_upload


operator_bp = Blueprint("operator", __name__, url_prefix="/operator")
logger = logging.getLogger(__name__)


def _current_operator():
    if not current_user.is_authenticated or current_user.role != "operator":
        abort(403)
    operator = current_user.operator
    if operator is None or operator.approval_status != "approved":
        abort(403)
    return operator


def _parse_utc_datetime(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _trip_confirmed_paid_bookings(trip):
    active_seats = [seat for seat in trip.bus.seats if seat.is_active]
    active_seat_ids = {seat.id for seat in active_seats}
    if not active_seat_ids:
        return active_seat_ids, []

    bookings = (
        Booking.query.join(Booking.payment)
        .filter(
            Booking.trip_id == trip.id,
            Booking.seat_id.in_(active_seat_ids),
            Booking.status == "confirmed",
            Payment.status == "paid",
        )
        .order_by(Booking.created_at.asc())
        .all()
    )
    bookings_by_seat = {booking.seat_id: booking for booking in bookings}
    return active_seat_ids, [
        bookings_by_seat[seat.id]
        for seat in active_seats
        if seat.id in bookings_by_seat
    ]


def _validated_image_upload(upload: FileStorage):
    if not upload.filename:
        return None
    extension = os.path.splitext(upload.filename)[1].lower()
    signatures = {
        ".jpg": lambda data: data.startswith(b"\xff\xd8\xff"),
        ".jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
        ".png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".webp": lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP",
    }
    if extension not in signatures:
        raise ValueError("Upload a JPG, PNG, or WebP image.")
    data = upload.stream.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("Bus images must be 5 MB or smaller.")
    if not data or not signatures[extension](data):
        raise ValueError("The uploaded file does not match a supported image format.")
    return extension, data


def _save_bus_image(upload: FileStorage):
    validated = _validated_image_upload(upload)
    if validated is None:
        return None
    extension, data = validated
    filename = f"{secrets.token_hex(16)}{extension}"
    directory = current_app.config["BUS_UPLOAD_FOLDER"]
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, filename), "xb") as image_file:
        image_file.write(data)
    return filename


def _remove_bus_image(filename):
    if not filename:
        return
    path = os.path.join(current_app.config["BUS_UPLOAD_FOLDER"], filename)
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError:
        logger.exception("Could not remove old bus image %s", filename)


@operator_bp.get("/")
@login_required
def dashboard():
    operator = _current_operator()
    buses = Bus.query.filter_by(operator_id=operator.id).order_by(Bus.name.asc()).all()
    trips = (
        Trip.query.join(Trip.bus)
        .filter(Bus.operator_id == operator.id)
        .order_by(Trip.departure_time.desc())
        .all()
    )
    bookings = (
        Booking.query.join(Booking.trip)
        .join(Trip.bus)
        .filter(Bus.operator_id == operator.id)
        .order_by(Booking.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template(
        "operators/dashboard.html",
        operator=operator,
        buses=buses,
        trips=trips,
        bookings=bookings,
    )


@operator_bp.route("/application", methods=["GET", "POST"])
@login_required
def application():
    if current_user.role != "operator" or current_user.operator is None:
        abort(403)
    operator = current_user.operator
    if operator.approval_status == "approved":
        return redirect(url_for("operator.dashboard"))
    if request.method == "POST":
        upload = request.files.get("license_document")
        if upload is None or not upload.filename:
            flash("Choose an updated operator licence document.", "danger")
        else:
            filename = None
            old_filename = operator.license_document_filename
            try:
                filename = save_private_upload(upload)
                operator.license_document_filename = filename
                operator.license_review_status = "pending"
                operator.approval_status = "pending"
                db.session.commit()
            except ValueError as error:
                flash(str(error), "danger")
            except SQLAlchemyError:
                db.session.rollback()
                if filename:
                    try:
                        os.remove(
                            os.path.join(current_app.config["PRIVATE_UPLOAD_FOLDER"], filename)
                        )
                    except OSError:
                        logger.exception("Could not remove unlinked operator licence")
                logger.exception("Could not resubmit operator licence %s", operator.id)
                flash("The updated licence could not be submitted.", "danger")
            else:
                if old_filename:
                    try:
                        os.remove(
                            os.path.join(current_app.config["PRIVATE_UPLOAD_FOLDER"], old_filename)
                        )
                    except FileNotFoundError:
                        pass
                    except OSError:
                        logger.exception("Could not remove replaced operator licence")
                logout_user()
                flash("Updated licence submitted for administrator review.", "success")
                return redirect(url_for("auth.login"))
    return render_template("operators/application.html", operator=operator)


@operator_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    operator = _current_operator()
    form = {
        "company_name": request.form.get("company_name", operator.company_name).strip(),
        "registration_number": request.form.get(
            "registration_number", operator.registration_number
        ).strip().upper(),
        "phone": request.form.get("phone", operator.phone or "").strip(),
        "email": request.form.get("email", operator.user.email).strip().lower(),
        "payment_method": request.form.get("payment_method", operator.payment_method or ""),
        "payment_account_name": request.form.get(
            "payment_account_name", operator.payment_account_name or ""
        ).strip(),
        "payment_account_number": request.form.get(
            "payment_account_number", operator.payment_account_number or ""
        ).strip(),
        "payment_instructions": request.form.get(
            "payment_instructions", operator.payment_instructions or ""
        ).strip(),
    }
    if request.method == "POST":
        if not form["company_name"] or not form["registration_number"] or not form["email"]:
            flash("Company name, registration number, and account email are required.", "danger")
        elif (
            len(form["company_name"]) > 120
            or len(form["registration_number"]) > 80
            or len(form["phone"]) > 30
            or len(form["email"]) > 120
            or "@" not in form["email"]
        ):
            flash("Check the company settings; one or more values are invalid or too long.", "danger")
        elif Operator.query.filter(
            func.lower(Operator.registration_number) == form["registration_number"].lower(),
            Operator.id != operator.id,
        ).first():
            flash("That company registration number is already in use.", "danger")
        elif User.query.filter(
            func.lower(User.email) == form["email"],
            User.id != current_user.id,
        ).first():
            flash("That account email is already in use.", "danger")
        elif (
            form["payment_method"] not in {"paybill", "till", "bank"}
            or not form["payment_account_name"]
            or not form["payment_account_number"]
        ):
            flash("Choose Paybill, Till, or bank transfer as your payment method.", "danger")
        elif (
            len(form["payment_account_name"]) > 120
            or len(form["payment_account_number"]) > 100
            or len(form["payment_instructions"]) > 500
        ):
            flash("Payment details exceed the allowed length.", "danger")
        else:
            operator.company_name = form["company_name"]
            operator.registration_number = form["registration_number"]
            operator.phone = form["phone"] or None
            operator.payment_method = form["payment_method"]
            operator.payment_account_name = form["payment_account_name"] or None
            operator.payment_account_number = form["payment_account_number"] or None
            operator.payment_instructions = form["payment_instructions"] or None
            current_user.email = form["email"]
            uploaded_license = request.files.get("license_document")
            new_license_filename = None
            old_license_filename = operator.license_document_filename
            try:
                if uploaded_license and uploaded_license.filename:
                    new_license_filename = save_private_upload(uploaded_license)
                    operator.license_document_filename = new_license_filename
                    operator.license_review_status = "pending"
                    operator.approval_status = "pending"
                db.session.commit()
            except ValueError as error:
                flash(str(error), "danger")
            except SQLAlchemyError:
                db.session.rollback()
                if new_license_filename:
                    try:
                        os.remove(
                            os.path.join(
                                current_app.config["PRIVATE_UPLOAD_FOLDER"],
                                new_license_filename,
                            )
                        )
                    except OSError:
                        logger.exception("Could not remove unlinked operator licence document")
                logger.exception("Could not update operator settings for %s", operator.id)
                flash("Company settings could not be saved.", "danger")
            else:
                if new_license_filename and old_license_filename:
                    try:
                        os.remove(
                            os.path.join(
                                current_app.config["PRIVATE_UPLOAD_FOLDER"],
                                old_license_filename,
                            )
                        )
                    except FileNotFoundError:
                        pass
                    except OSError:
                        logger.exception("Could not remove replaced operator licence document")
                if new_license_filename:
                    flash("Company settings saved. Your replacement licence is awaiting administrator review.", "warning")
                    return redirect(url_for("operator.application"))
                flash("Company settings updated.", "success")
                return redirect(url_for("operator.settings"))
    return render_template("operators/settings.html", operator=operator, form=form)


@operator_bp.route("/buses/<int:bus_id>", methods=["GET", "POST"])
@login_required
def edit_bus(bus_id):
    operator = _current_operator()
    bus = Bus.query.filter_by(id=bus_id, operator_id=operator.id).first_or_404()
    form = {
        "name": request.form.get("name", bus.name).strip(),
        "registration_number": request.form.get(
            "registration_number", bus.registration_number
        ).strip().upper(),
        "model": request.form.get("model", bus.model or "").strip(),
    }
    if request.method == "POST":
        image_filename = None
        remove_image = request.form.get("remove_image") == "1"
        try:
            upload = request.files.get("vehicle_image")
            if upload and upload.filename:
                image_filename = _save_bus_image(upload)
        except ValueError as error:
            flash(str(error), "danger")
        except OSError:
            logger.exception("Could not store uploaded vehicle image for bus %s", bus.id)
            flash("The image could not be stored. Check the server's upload directory.", "danger")
        else:
            duplicate = Bus.query.filter(
                func.lower(Bus.registration_number) == form["registration_number"].lower(),
                Bus.id != bus.id,
            ).first()
            if not form["name"] or not form["registration_number"]:
                flash("Bus name and registration number are required.", "danger")
            elif len(form["name"]) > 100 or len(form["registration_number"]) > 30 or len(form["model"]) > 100:
                flash("One or more bus fields exceed the allowed length.", "danger")
            elif duplicate:
                flash("Another bus already uses that registration number.", "danger")
            else:
                old_image = bus.vehicle_image_filename
                bus.name = form["name"]
                bus.registration_number = form["registration_number"]
                bus.model = form["model"] or None
                if image_filename:
                    bus.vehicle_image_filename = image_filename
                elif remove_image:
                    bus.vehicle_image_filename = None
                try:
                    db.session.commit()
                except SQLAlchemyError:
                    db.session.rollback()
                    if image_filename:
                        _remove_bus_image(image_filename)
                    logger.exception("Could not update bus %s", bus.id)
                    flash("Bus settings could not be saved.", "danger")
                else:
                    if image_filename or remove_image:
                        _remove_bus_image(old_image)
                    flash("Bus settings updated.", "success")
                    return redirect(url_for("operator.edit_bus", bus_id=bus.id))
        if image_filename:
            _remove_bus_image(image_filename)
    return render_template("operators/edit_bus.html", bus=bus, form=form)


@operator_bp.get("/buses/<int:bus_id>/image")
def bus_image(bus_id):
    bus = db.session.get(Bus, bus_id)
    if bus is None or not bus.vehicle_image_filename:
        abort(404)
    return send_from_directory(
        current_app.config["BUS_UPLOAD_FOLDER"],
        bus.vehicle_image_filename,
        max_age=3600,
    )


@operator_bp.route("/buses/new", methods=["GET", "POST"])
@login_required
def new_bus():
    operator = _current_operator()
    form = {
        "registration_number": request.form.get("registration_number", "").strip().upper(),
        "name": request.form.get("name", "").strip(),
        "model": request.form.get("model", "").strip(),
        "capacity": request.form.get("capacity", "").strip(),
    }

    if request.method == "POST":
        try:
            capacity = int(form["capacity"])
        except ValueError:
            capacity = 0

        if not form["registration_number"] or not form["name"]:
            flash("Registration number and bus name are required.", "danger")
        elif len(form["registration_number"]) > 30 or len(form["name"]) > 100 or len(form["model"]) > 100:
            flash("One or more bus fields exceed the allowed length.", "danger")
        elif capacity < 1 or capacity > 100:
            flash("Capacity must be between 1 and 100 seats.", "danger")
        elif Bus.query.filter(func.lower(Bus.registration_number) == form["registration_number"].lower()).first():
            flash("A bus with that registration number already exists.", "danger")
        else:
            try:
                upload = request.files.get("vehicle_image")
                image_filename = _save_bus_image(upload) if upload and upload.filename else None
            except ValueError as error:
                flash(str(error), "danger")
            except OSError:
                logger.exception("Could not store uploaded vehicle image for operator %s", operator.id)
                flash("The image could not be stored. Check the server's upload directory.", "danger")
            else:
                bus = Bus(
                    operator_id=operator.id,
                    registration_number=form["registration_number"],
                    name=form["name"],
                    model=form["model"] or None,
                    capacity=capacity,
                    status="active",
                    vehicle_image_filename=image_filename,
                )
                bus.seats = [
                    Seat(seat_number=str(number), seat_type="standard")
                    for number in range(1, capacity + 1)
                ]
                db.session.add(bus)
                try:
                    db.session.commit()
                except SQLAlchemyError:
                    db.session.rollback()
                    if image_filename:
                        _remove_bus_image(image_filename)
                    logger.exception("Could not create bus for operator %s", operator.id)
                    flash("The bus could not be saved. Check its registration number and try again.", "danger")
                else:
                    flash(f"{bus.name} was added with {capacity} seats.", "success")
                    return redirect(url_for("operator.dashboard"))

    return render_template("operators/new_bus.html", form=form)


@operator_bp.route("/routes/new", methods=["GET", "POST"])
@login_required
def new_route():
    _current_operator()
    form = {
        "origin": request.form.get("origin", "").strip(),
        "destination": request.form.get("destination", "").strip(),
        "distance_km": request.form.get("distance_km", "").strip(),
        "estimated_duration_minutes": request.form.get("estimated_duration_minutes", "").strip(),
        "stops_json": request.form.get("stops_json", "[]"),
    }

    if request.method == "POST":
        stops_raw = request.form.get("stops_json", "[]")
        if not form["origin"] or not form["destination"]:
            flash("Origin and destination are required.", "danger")
        elif form["origin"].casefold() == form["destination"].casefold():
            flash("Origin and destination must be different.", "danger")
        elif len(form["origin"]) > 100 or len(form["destination"]) > 100:
            flash("Location names must be 100 characters or fewer.", "danger")
        elif (
            form["origin"].casefold() not in KENYAN_PLACE_NAMES
            or form["destination"].casefold() not in KENYAN_PLACE_NAMES
        ):
            flash("Choose an origin and destination from the Kenyan places list.", "danger")
        else:
            try:
                distance = Decimal(form["distance_km"]) if form["distance_km"] else None
                duration = int(form["estimated_duration_minutes"]) if form["estimated_duration_minutes"] else None
                stops_data = json.loads(stops_raw)
            except (InvalidOperation, ValueError, TypeError):
                flash("Enter a valid distance and estimated duration.", "danger")
            else:
                stops_valid = (
                    isinstance(stops_data, list)
                    and 2 <= len(stops_data) <= 30
                    and all(
                        isinstance(stop, dict)
                        and isinstance(stop.get("name"), str)
                        and 0 < len(stop["name"].strip()) <= 120
                        and isinstance(stop.get("latitude"), (int, float))
                        and not isinstance(stop.get("latitude"), bool)
                        and isinstance(stop.get("longitude"), (int, float))
                        and not isinstance(stop.get("longitude"), bool)
                        and math.isfinite(stop["latitude"])
                        and math.isfinite(stop["longitude"])
                        and -90 <= stop["latitude"] <= 90
                        and -180 <= stop["longitude"] <= 180
                        for stop in stops_data
                    )
                )
                if not stops_valid:
                    flash("Add at least two valid named route stops using the map.", "danger")
                elif (
                    stops_data[0]["name"].strip().casefold() != form["origin"].casefold()
                    or stops_data[-1]["name"].strip().casefold() != form["destination"].casefold()
                ):
                    flash("The first and last mapped stops must match the route origin and destination.", "danger")
                elif distance is not None and (not distance.is_finite() or distance <= 0):
                    flash("Distance must be a positive number.", "danger")
                elif duration is not None and duration <= 0:
                    flash("Estimated duration must be a positive number of minutes.", "danger")
                elif Route.query.filter(
                    func.lower(Route.origin) == form["origin"].lower(),
                    func.lower(Route.destination) == form["destination"].lower(),
                ).first():
                    flash("That route already exists.", "danger")
                else:
                    route = Route(
                        origin=form["origin"],
                        destination=form["destination"],
                        distance_km=distance,
                        estimated_duration_minutes=duration,
                    )
                    route.stops = [
                        RouteStop(
                            name=stop["name"].strip(),
                            sequence=index,
                            latitude=stop["latitude"],
                            longitude=stop["longitude"],
                        )
                        for index, stop in enumerate(stops_data)
                    ]
                    db.session.add(route)
                    try:
                        db.session.commit()
                    except SQLAlchemyError:
                        db.session.rollback()
                        logger.exception("Could not create route %s to %s", form["origin"], form["destination"])
                        flash("The route could not be saved. It may already exist.", "danger")
                    else:
                        flash("Route and its saved passenger pickup stops were added.", "success")
                        return redirect(url_for("operator.dashboard"))

    return render_template(
        "operators/new_route.html",
        form=form,
        kenyan_places=KENYAN_PLACES,
    )


@operator_bp.route("/routes/<int:route_id>/stops", methods=["GET", "POST"])
@login_required
def edit_route_stops(route_id):
    _current_operator()
    route = db.session.get(Route, route_id)
    if route is None:
        abort(404)
    existing_stops = [
        {
            "name": stop.name,
            "latitude": stop.latitude,
            "longitude": stop.longitude,
        }
        for stop in route.stops
    ]
    stops_json = request.form.get("stops_json", json.dumps(existing_stops))
    if request.method == "POST":
        try:
            stops_data = json.loads(stops_json)
        except (ValueError, TypeError):
            stops_data = None
        stops_valid = (
            isinstance(stops_data, list)
            and 2 <= len(stops_data) <= 30
            and all(
                isinstance(stop, dict)
                and isinstance(stop.get("name"), str)
                and 0 < len(stop["name"].strip()) <= 120
                and isinstance(stop.get("latitude"), (int, float))
                and not isinstance(stop.get("latitude"), bool)
                and isinstance(stop.get("longitude"), (int, float))
                and not isinstance(stop.get("longitude"), bool)
                and math.isfinite(stop["latitude"])
                and math.isfinite(stop["longitude"])
                and -90 <= stop["latitude"] <= 90
                and -180 <= stop["longitude"] <= 180
                for stop in stops_data
            )
        )
        if not stops_valid:
            flash("Add at least two valid named route stops using the map.", "danger")
        elif (
            stops_data[0]["name"].strip().casefold() != route.origin.casefold()
            or stops_data[-1]["name"].strip().casefold() != route.destination.casefold()
        ):
            flash("The first and last stops must match this route's origin and destination.", "danger")
        else:
            route.stops = [
                RouteStop(
                    name=stop["name"].strip(),
                    sequence=index,
                    latitude=stop["latitude"],
                    longitude=stop["longitude"],
                )
                for index, stop in enumerate(stops_data)
            ]
            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                logger.exception("Could not update stops for route %s", route.id)
                flash("Route stops could not be saved.", "danger")
            else:
                flash("Passenger route stops updated.", "success")
                return redirect(url_for("operator.new_trip"))
    return render_template(
        "operators/edit_route_stops.html",
        route=route,
        stops_json=stops_json,
    )


@operator_bp.route("/trips/new", methods=["GET", "POST"])
@login_required
def new_trip():
    operator = _current_operator()
    buses = (
        Bus.query.filter_by(operator_id=operator.id, status="active")
        .order_by(Bus.name.asc())
        .all()
    )
    routes = Route.query.order_by(Route.origin.asc(), Route.destination.asc()).all()
    drivers = Driver.query.filter_by(
        operator_id=operator.id,
        review_status="approved",
    ).order_by(Driver.full_name.asc()).all()
    form = {
        "bus_id": request.form.get("bus_id", ""),
        "route_id": request.form.get("route_id", ""),
        "departure_time": request.form.get("departure_time", ""),
        "arrival_time": request.form.get("arrival_time", ""),
        "price": request.form.get("price", "").strip(),
        "driver_id": request.form.get("driver_id", ""),
    }

    if request.method == "POST":
        try:
            bus_id = int(form["bus_id"])
            route_id = int(form["route_id"])
            driver_id = int(form["driver_id"]) if form["driver_id"] else None
            departure = _parse_utc_datetime(form["departure_time"])
            arrival = _parse_utc_datetime(form["arrival_time"])
            price = Decimal(form["price"])
        except (ValueError, InvalidOperation):
            flash("Enter a valid bus, route, schedule, and fare.", "danger")
        else:
            bus = db.session.get(Bus, bus_id)
            route = db.session.get(Route, route_id)
            driver = db.session.get(Driver, driver_id) if driver_id else None
            if bus is None or bus.operator_id != operator.id or bus.status != "active":
                flash("Choose an active bus owned by your company.", "danger")
            elif route is None:
                flash("Choose a valid route.", "danger")
            elif len(route.stops) < 2:
                flash("This route needs at least two mapped stops before it can be scheduled.", "danger")
            elif driver_id and (
                driver is None
                or driver.operator_id != operator.id
                or driver.review_status != "approved"
            ):
                flash("Choose a driver with an approved licence.", "danger")
            elif not bus.seats:
                flash("This bus has no seats. Add a bus with seat capacity before scheduling it.", "danger")
            elif departure <= datetime.now(timezone.utc):
                flash("Departure must be in the future (times are entered in UTC).", "danger")
            elif arrival <= departure:
                flash("Arrival must be after departure.", "danger")
            elif not price.is_finite() or price <= 0:
                flash("Fare must be greater than zero.", "danger")
            else:
                trip = Trip(
                    bus=bus,
                    route=route,
                    driver=driver,
                    departure_time=departure,
                    arrival_time=arrival,
                    price=price,
                    status="scheduled",
                )
                trip.seat_availability = [
                    SeatAvailability(seat=seat, status="available")
                    for seat in bus.seats
                    if seat.is_active
                ]
                db.session.add(trip)
                try:
                    db.session.commit()
                except SQLAlchemyError:
                    db.session.rollback()
                    logger.exception("Could not create trip for operator %s", operator.id)
                    flash("The trip could not be saved. Please review the schedule and try again.", "danger")
                else:
                    flash("Trip scheduled and seats opened for booking.", "success")
                    return redirect(url_for("operator.dashboard"))

    return render_template(
        "operators/new_trip.html",
        buses=buses,
        routes=routes,
        drivers=drivers,
        form=form,
    )


@operator_bp.get("/trips/<int:trip_id>/bookings")
@login_required
def trip_bookings(trip_id):
    operator = _current_operator()
    trip = (
        Trip.query.join(Trip.bus)
        .filter(Trip.id == trip_id, Bus.operator_id == operator.id)
        .first_or_404()
    )
    bookings = (
        Booking.query.filter_by(trip_id=trip.id)
        .order_by(Booking.created_at.asc())
        .all()
    )
    active_seat_ids, confirmed_paid_bookings = _trip_confirmed_paid_bookings(trip)
    return render_template(
        "operators/trip_bookings.html",
        trip=trip,
        bookings=bookings,
        active_seat_count=len(active_seat_ids),
        confirmed_paid_seat_count=len(confirmed_paid_bookings),
        trip_is_full=bool(active_seat_ids)
        and len(confirmed_paid_bookings) == len(active_seat_ids),
    )


@operator_bp.route("/drivers/new", methods=["GET", "POST"])
@login_required
def new_driver():
    operator = _current_operator()
    form = {
        "full_name": request.form.get("full_name", "").strip(),
        "phone": request.form.get("phone", "").strip(),
        "license_number": request.form.get("license_number", "").strip().upper(),
    }
    if request.method == "POST":
        upload = request.files.get("license_document")
        if not all(form.values()) or upload is None or not upload.filename:
            flash("Name, phone, licence number, and licence document are required.", "danger")
        elif (
            len(form["full_name"]) > 120
            or len(form["phone"]) > 30
            or len(form["license_number"]) > 80
        ):
            flash("One or more driver details exceed the allowed length.", "danger")
        elif Driver.query.filter_by(license_number=form["license_number"]).first():
            flash("That driver licence number is already on file.", "danger")
        else:
            filename = None
            try:
                filename = save_private_upload(upload)
                driver = Driver(
                    operator=operator,
                    full_name=form["full_name"],
                    phone=form["phone"],
                    license_number=form["license_number"],
                    license_document_filename=filename,
                    review_status="pending",
                )
                db.session.add(driver)
                db.session.commit()
            except ValueError as error:
                flash(str(error), "danger")
            except SQLAlchemyError:
                db.session.rollback()
                if filename:
                    try:
                        os.remove(
                            os.path.join(
                                current_app.config["PRIVATE_UPLOAD_FOLDER"],
                                filename,
                            )
                        )
                    except OSError:
                        logger.exception("Could not remove unlinked driver licence document")
                logger.exception("Could not add driver for operator %s", operator.id)
                flash("The driver could not be saved.", "danger")
            else:
                flash("Driver submitted for administrator licence review.", "success")
                return redirect(url_for("operator.drivers"))
    return render_template("operators/driver_form.html", form=form, driver=None)


@operator_bp.get("/drivers")
@login_required
def drivers():
    operator = _current_operator()
    drivers = Driver.query.filter_by(operator_id=operator.id).order_by(Driver.full_name.asc()).all()
    return render_template("operators/drivers.html", drivers=drivers)


@operator_bp.route("/drivers/<int:driver_id>", methods=["GET", "POST"])
@login_required
def edit_driver(driver_id):
    operator = _current_operator()
    driver = Driver.query.filter_by(id=driver_id, operator_id=operator.id).first_or_404()
    form = {
        "full_name": request.form.get("full_name", driver.full_name).strip(),
        "phone": request.form.get("phone", driver.phone).strip(),
        "license_number": request.form.get(
            "license_number", driver.license_number
        ).strip().upper(),
    }
    if request.method == "POST":
        upload = request.files.get("license_document")
        duplicate = Driver.query.filter(
            func.lower(Driver.license_number) == form["license_number"].lower(),
            Driver.id != driver.id,
        ).first()
        if not all(form.values()):
            flash("Name, phone, and licence number are required.", "danger")
        elif (
            len(form["full_name"]) > 120
            or len(form["phone"]) > 30
            or len(form["license_number"]) > 80
        ):
            flash("One or more driver details exceed the allowed length.", "danger")
        elif duplicate:
            flash("That driver licence number is already on file.", "danger")
        else:
            new_filename = None
            old_filename = driver.license_document_filename
            try:
                if upload and upload.filename:
                    new_filename = save_private_upload(upload)
                driver.full_name = form["full_name"]
                driver.phone = form["phone"]
                driver.license_number = form["license_number"]
                if new_filename:
                    driver.license_document_filename = new_filename
                driver.review_status = "pending"
                db.session.commit()
            except ValueError as error:
                flash(str(error), "danger")
            except SQLAlchemyError:
                db.session.rollback()
                if new_filename:
                    try:
                        os.remove(
                            os.path.join(
                                current_app.config["PRIVATE_UPLOAD_FOLDER"],
                                new_filename,
                            )
                        )
                    except OSError:
                        logger.exception("Could not remove unlinked driver document")
                logger.exception("Could not update driver %s", driver.id)
                flash("The driver details could not be saved.", "danger")
            else:
                if new_filename and old_filename:
                    try:
                        os.remove(
                            os.path.join(
                                current_app.config["PRIVATE_UPLOAD_FOLDER"],
                                old_filename,
                            )
                        )
                    except FileNotFoundError:
                        pass
                    except OSError:
                        logger.exception("Could not remove replaced driver licence document")
                flash("Driver details saved and submitted for licence review.", "success")
                return redirect(url_for("operator.drivers"))
    return render_template("operators/driver_form.html", form=form, driver=driver)


@operator_bp.get("/drivers/<int:driver_id>/license")
@login_required
def driver_license(driver_id):
    operator = _current_operator()
    driver = Driver.query.filter_by(id=driver_id, operator_id=operator.id).first_or_404()
    return send_from_directory(
        current_app.config["PRIVATE_UPLOAD_FOLDER"],
        driver.license_document_filename,
        as_attachment=True,
        download_name="driver-license" + os.path.splitext(driver.license_document_filename)[1],
    )


@operator_bp.get("/bookings/<int:booking_id>/payment-proof")
@login_required
def payment_proof(booking_id):
    operator = _current_operator()
    booking = (
        Booking.query.join(Booking.trip)
        .join(Trip.bus)
        .filter(Booking.id == booking_id, Bus.operator_id == operator.id)
        .first_or_404()
    )
    if not booking.payment or not booking.payment.proof_filename:
        abort(404)
    return send_from_directory(
        current_app.config["PRIVATE_UPLOAD_FOLDER"],
        booking.payment.proof_filename,
        as_attachment=True,
        download_name="payment-proof" + os.path.splitext(booking.payment.proof_filename)[1],
    )


@operator_bp.post("/trips/<int:trip_id>/bookings/<int:booking_id>/confirm-payment")
@login_required
def confirm_payment(trip_id, booking_id):
    operator = _current_operator()
    booking = (
        Booking.query.join(Booking.trip)
        .join(Trip.bus)
        .filter(
            Booking.id == booking_id,
            Booking.trip_id == trip_id,
            Bus.operator_id == operator.id,
        )
        .first_or_404()
    )
    payment = booking.payment
    trip = booking.trip
    if (
        payment is None
        or payment.method != "manual"
        or payment.status != "submitted"
        or booking.status != "pending_payment"
    ):
        flash("Only a submitted manual payment can be confirmed.", "warning")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))

    claim = db.session.execute(
        update(Payment)
        .where(Payment.id == payment.id, Payment.status == "submitted")
        .values(
            status="paid",
            paid_at=datetime.now(timezone.utc),
            confirmed_by_operator_id=operator.id,
        )
    )
    if claim.rowcount != 1:
        db.session.rollback()
        flash("This payment was already reviewed. Refresh the manifest.", "warning")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))
    db.session.refresh(payment)
    booking.status = "confirmed"
    if booking.ticket is not None:
        booking.ticket.status = "issued"
        booking.ticket.issued_at = datetime.now(timezone.utc)
    departure_date = _as_utc(trip.departure_time).strftime("%A, %d %B %Y")
    db.session.add(
        Notification(
            user_id=booking.passenger.user_id,
            booking_id=booking.id,
            title="Payment confirmed",
            message=(
                f"PAYMENT CONFIRMED AND RECEIVED. SEAT {booking.seat.seat_number} "
                f"IS RESERVED FOR YOU. THANK YOU AND HAVE SAFE TRAVELS ON "
                f"{departure_date.upper()}."
            ),
        )
    )
    db.session.add(
        Notification(
            user_id=operator.user_id,
            booking_id=booking.id,
            title="Passenger payment approved",
            message=(
                f"You approved {booking.passenger.full_name}'s payment for seat "
                f"{booking.seat.seat_number} on {trip.route.origin} to "
                f"{trip.route.destination}."
            ),
        )
    )
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not confirm payment for booking %s", booking.id)
        flash("Payment confirmation could not be saved.", "danger")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))

    email_sent = False
    try:
        send_booking_confirmation(booking)
        email_sent = True
    except (EmailConfigurationError, OSError, smtplib.SMTPException):
        logger.exception(
            "Payment is confirmed, but booking email failed for booking %s",
            booking.id,
        )

    if email_sent:
        flash("Payment confirmed, in-app notification created, ticket issued, and email sent.", "success")
    else:
        flash("Payment confirmed and in-app notification created, but email delivery failed.", "warning")
    return redirect(url_for("operator.trip_bookings", trip_id=trip.id))


@operator_bp.post("/trips/<int:trip_id>/ready-to-depart")
@login_required
def mark_trip_ready_to_depart(trip_id):
    operator = _current_operator()
    trip = (
        Trip.query.join(Trip.bus)
        .filter(Trip.id == trip_id, Bus.operator_id == operator.id)
        .first_or_404()
    )
    if trip.status != "scheduled":
        flash("This trip is no longer scheduled for departure.", "warning")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))

    active_seat_ids, confirmed_paid_bookings = _trip_confirmed_paid_bookings(trip)
    trip_is_full = bool(active_seat_ids) and len(confirmed_paid_bookings) == len(active_seat_ids)
    if not trip_is_full:
        flash(
            "The trip can only be marked ready when every active seat has a paid, confirmed booking.",
            "warning",
        )
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))

    claim = db.session.execute(
        update(Trip)
        .where(Trip.id == trip.id, Trip.status == "scheduled")
        .values(status="ready_to_depart")
    )
    if claim.rowcount != 1:
        db.session.rollback()
        flash("This trip was already marked ready. Refresh the manifest.", "warning")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))

    for booking in confirmed_paid_bookings:
        db.session.add(
            Notification(
                user_id=booking.passenger.user_id,
                booking_id=booking.id,
                title="Trip has started",
                message="THE TRIP HAS STARTED SAFE TRAVELS",
            )
        )
    db.session.add(
        Notification(
            user_id=operator.user_id,
            title="Trip start recorded",
            message=(
                f"You marked the {trip.route.origin} to {trip.route.destination} "
                "trip as started. Confirmed passengers were notified."
            ),
        )
    )
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not mark trip %s ready to depart", trip.id)
        flash("Trip readiness and passenger notifications could not be saved.", "danger")
    else:
        flash("Trip marked ready to depart and all confirmed passengers were notified in the system.", "success")
    return redirect(url_for("operator.trip_bookings", trip_id=trip.id))


@operator_bp.post("/trips/<int:trip_id>/bookings/<int:booking_id>/needs-correction")
@login_required
def request_payment_correction(trip_id, booking_id):
    operator = _current_operator()
    booking = (
        Booking.query.join(Booking.trip)
        .join(Trip.bus)
        .filter(
            Booking.id == booking_id,
            Booking.trip_id == trip_id,
            Bus.operator_id == operator.id,
        )
        .first_or_404()
    )
    payment = booking.payment
    trip = booking.trip
    note = request.form.get("operator_note", "").strip()
    if (
        payment is None
        or payment.method != "manual"
        or payment.status != "submitted"
        or not note
        or len(note) > 255
    ):
        flash("Provide a short correction note for a submitted manual payment.", "warning")
        return redirect(url_for("operator.trip_bookings", trip_id=trip.id))
    claim = db.session.execute(
        update(Payment)
        .where(Payment.id == payment.id, Payment.status == "submitted")
        .values(status="rejected", operator_note=note)
    )
    if claim.rowcount != 1:
        db.session.rollback()
        flash("This payment was already reviewed. Refresh the manifest.", "warning")
    else:
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            logger.exception("Could not request payment correction for booking %s", booking.id)
            flash("Payment feedback could not be saved.", "danger")
        else:
            flash("Correction request saved. The passenger can update their reference.", "success")
    return redirect(url_for("operator.trip_bookings", trip_id=trip.id))


@operator_bp.post("/trips/<int:trip_id>/location")
@login_required
def update_trip_location(trip_id):
    operator = _current_operator()
    trip = (
        Trip.query.join(Trip.bus)
        .filter(Trip.id == trip_id, Bus.operator_id == operator.id)
        .first_or_404()
    )
    payload = request.get_json(silent=True) or {}
    location = trip.live_location
    if payload.get("is_sharing") is False:
        if location is not None:
            location.is_sharing = False
            location.updated_at = datetime.now(timezone.utc)
    else:
        now = datetime.now(timezone.utc)
        if (
            now < _as_utc(trip.departure_time) - timedelta(minutes=30)
            or now > _as_utc(trip.arrival_time)
        ):
            return {"error": "Live GPS sharing is available from 30 minutes before departure until arrival."}, 409
        latitude = payload.get("latitude")
        longitude = payload.get("longitude")
        accuracy = payload.get("accuracy")
        if (
            not isinstance(latitude, (int, float))
            or isinstance(latitude, bool)
            or not isinstance(longitude, (int, float))
            or isinstance(longitude, bool)
            or not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
            or (
                accuracy is not None
                and (
                    not isinstance(accuracy, (int, float))
                    or isinstance(accuracy, bool)
                    or not math.isfinite(accuracy)
                    or accuracy < 0
                )
            )
        ):
            return {"error": "Valid GPS coordinates and accuracy are required."}, 400
        if location is None:
            location = TripLocation(trip=trip)
            db.session.add(location)
        location.latitude = latitude
        location.longitude = longitude
        location.accuracy_m = accuracy
        location.updated_at = datetime.now(timezone.utc)
        location.is_sharing = True
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not update live location for trip %s", trip.id)
        return {"error": "The location update could not be saved."}, 500
    return {"ok": True, "is_sharing": bool(location and location.is_sharing)}
