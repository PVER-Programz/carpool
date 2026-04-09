"""Profiles blueprint routes."""
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from . import profiles_bp
from ...extensions import db
from ...models.user import User
from ...models.rider_profile import RiderProfile
from ...models.vehicle import Vehicle
from ...models.booking import Booking
from ...models.route import Route
from ...models.notification import Notification


@profiles_bp.route("/")
@login_required
def profile():
    bookings = (
        Booking.query
        .filter_by(passenger_user_id=current_user.id)
        .order_by(Booking.created_at.desc())
        .limit(5)
        .all()
    )
    my_routes = []
    if current_user.is_rider:
        my_routes = (
            Route.query
            .filter_by(rider_user_id=current_user.id)
            .order_by(Route.departure_datetime.desc())
            .limit(5)
            .all()
        )
    return render_template(
        "profiles/profile.html",
        user=current_user,
        bookings=bookings,
        my_routes=my_routes,
    )


@profiles_bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        current_user.name = request.form.get("name", current_user.name).strip()
        current_user.phone = request.form.get("phone", "").strip()
        current_user.telegram_id = request.form.get("telegram_id", "").strip()
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profiles.profile"))
    return render_template("profiles/edit_profile.html", user=current_user)


@profiles_bp.route("/register-rider", methods=["GET", "POST"])
@login_required
def register_rider():
    if current_user.is_rider and current_user.rider_profile:
        flash("You are already registered as a rider.", "info")
        return redirect(url_for("profiles.profile"))

    if request.method == "POST":
        if not current_user.profile_complete():
            flash("Please complete your basic profile (name, phone) first.", "warning")
            return redirect(url_for("profiles.edit_profile"))

        vehicle_type = request.form.get("vehicle_type", "").strip()
        vehicle_model = request.form.get("vehicle_model", "").strip()
        vehicle_number = request.form.get("vehicle_number", "").strip()
        seat_capacity = int(request.form.get("seat_capacity", 1))
        helmet_available = request.form.get("helmet_available") == "on"

        if not all([vehicle_type, vehicle_model, vehicle_number]):
            flash("All vehicle fields are required.", "danger")
            return render_template("profiles/register_rider.html")

        rider_profile = RiderProfile(
            user_id=current_user.id,
            helmet_available=helmet_available,
        )
        first_vehicle = Vehicle(
            user_id=current_user.id,
            type=vehicle_type,
            model=vehicle_model,
            number=vehicle_number,
            seat_capacity=seat_capacity,
        )
        current_user.is_rider = True
        db.session.add_all([rider_profile, first_vehicle])
        db.session.commit()
        flash("You are now registered as a rider! Start publishing routes.", "success")
        return redirect(url_for("profiles.profile"))

    return render_template("profiles/register_rider.html")


@profiles_bp.route("/<int:user_id>")
@login_required
def public_profile(user_id):
    user = User.query.get_or_404(user_id)
    return render_template("profiles/public_profile.html", user=user)


@profiles_bp.route("/my-bookings")
@login_required
def my_bookings():
    bookings = (
        Booking.query
        .filter_by(passenger_user_id=current_user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    return render_template("bookings/my_bookings.html", bookings=bookings)

@profiles_bp.route("/vehicles", methods=["GET", "POST"])
@login_required
def manage_vehicles():
    if not current_user.is_rider:
        flash("Register as a rider first.", "warning")
        return redirect(url_for("profiles.register_rider"))

    if request.method == "POST":
        vehicle_type = request.form.get("vehicle_type", "car")
        vehicle_model = request.form.get("vehicle_model", "").strip()
        vehicle_number = request.form.get("vehicle_number", "").strip()
        seat_capacity = int(request.form.get("seat_capacity", 1))

        if vehicle_model and vehicle_number:
            v = Vehicle(
                user_id=current_user.id,
                type=vehicle_type, model=vehicle_model,
                number=vehicle_number, seat_capacity=seat_capacity
            )
            db.session.add(v)
            db.session.commit()
            flash("Vehicle added.", "success")
        else:
            flash("Model and number are required.", "danger")
        return redirect(url_for("profiles.manage_vehicles"))

    return render_template("profiles/vehicles.html", vehicles=current_user.vehicles)

@profiles_bp.route("/vehicles/<int:v_id>/delete", methods=["POST"])
@login_required
def delete_vehicle(v_id):
    v = Vehicle.query.get_or_404(v_id)
    if v.user_id != current_user.id:
        flash("Not authorized.", "danger")
        return redirect(url_for("profiles.manage_vehicles"))
    db.session.delete(v)
    db.session.commit()
    flash("Vehicle deleted.", "info")
    return redirect(url_for("profiles.manage_vehicles"))

@profiles_bp.route("/notifications")
@login_required
def notifications():
    notifs = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    # Mark all as read when viewed
    for n in notifs:
        if not n.is_read:
            n.is_read = True
    db.session.commit()
    return render_template("profiles/notifications.html", notifications=notifs)
