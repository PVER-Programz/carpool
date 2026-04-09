"""Bookings blueprint routes: pickup/drop selection, summary, confirm, cancel, review."""
import json
from datetime import datetime
from flask import (
    render_template, redirect, url_for, flash,
    request, session, jsonify
)
from flask_login import login_required, current_user

from . import bookings_bp
from ...extensions import db
from ...models.route import Route
from ...models.booking import Booking
from ...models.review import Review
from ...services.booking_service import book_seat, cancel_booking, accept_booking, reject_booking
from ...services.map_service import nearest_point_on_polyline, polyline_segment_distance, eta_along_route
from ...services.fare_service import calculate_fare, co2_saved_grams, format_fare
from ...services.geocoding_service import reverse_geocode


@bookings_bp.route("/book/<int:route_id>")
@login_required
def pickup_drop(route_id):
    """Pickup and drop pin selection page."""
    route = Route.query.get_or_404(route_id)
    if route.status != "active":
        flash("This route is no longer available.", "danger")
        return redirect(url_for("rides.passenger_search"))

    if route.seats_available <= 0:
        flash("This route is full. You can join the waitlist.", "warning")

    search = session.get("last_search", {})
    return render_template(
        "bookings/pickup_drop.html",
        route=route,
        search=search,
    )


@bookings_bp.route("/book/<int:route_id>/summary", methods=["GET", "POST"])
@login_required
def booking_summary(route_id):
    """Booking summary after pin placement."""
    route = Route.query.get_or_404(route_id)
    search = session.get("last_search", {})

    try:
        pickup_lat = float(request.args.get("pickup_lat") or request.form.get("pickup_lat"))
        pickup_lng = float(request.args.get("pickup_lng") or request.form.get("pickup_lng"))
        drop_lat = float(request.args.get("drop_lat") or request.form.get("drop_lat"))
        drop_lng = float(request.args.get("drop_lng") or request.form.get("drop_lng"))
    except (TypeError, ValueError):
        flash("Invalid pin positions. Please try again.", "danger")
        return redirect(url_for("bookings.pickup_drop", route_id=route_id))

    polyline = route.get_polyline()
    _, _, pickup_idx, pickup_dist = nearest_point_on_polyline(polyline, pickup_lat, pickup_lng)
    _, _, drop_idx, drop_dist = nearest_point_on_polyline(polyline, drop_lat, drop_lng)

    if pickup_idx >= drop_idx:
        flash("Drop point must be after pickup point along the route.", "danger")
        return redirect(url_for("bookings.pickup_drop", route_id=route_id))

    ride_distance_km = polyline_segment_distance(polyline, pickup_idx, drop_idx)
    fare = calculate_fare(ride_distance_km, route.price_per_km)

    src_lat = float(search.get("src_lat", pickup_lat))
    src_lng = float(search.get("src_lng", pickup_lng))
    dst_lat = float(search.get("dst_lat", drop_lat))
    dst_lng = float(search.get("dst_lng", drop_lng))
    walk_to_pickup = pickup_dist * 1.3
    walk_from_drop = drop_dist * 1.3

    pickup_eta = eta_along_route(polyline, pickup_idx, route.departure_datetime)
    drop_eta = eta_along_route(polyline, drop_idx, route.departure_datetime)

    pickup_address = reverse_geocode(pickup_lat, pickup_lng)
    drop_address = reverse_geocode(drop_lat, drop_lng)
    co2 = co2_saved_grams(ride_distance_km, route.vehicle_type)

    # Store in session for confirm step
    session["booking_preview"] = {
        "pickup_lat": pickup_lat, "pickup_lng": pickup_lng,
        "drop_lat": drop_lat, "drop_lng": drop_lng,
        "src_lat": src_lat, "src_lng": src_lng,
        "dst_lat": dst_lat, "dst_lng": dst_lng,
        "ride_distance_km": ride_distance_km,
        "walk_to_pickup_km": walk_to_pickup,
        "walk_from_drop_km": walk_from_drop,
        "fare": fare,
    }

    return render_template(
        "bookings/summary.html",
        route=route,
        pickup_lat=pickup_lat, pickup_lng=pickup_lng,
        drop_lat=drop_lat, drop_lng=drop_lng,
        pickup_address=pickup_address, drop_address=drop_address,
        ride_distance_km=round(ride_distance_km, 2),
        walk_to_pickup=round(walk_to_pickup, 2),
        walk_from_drop=round(walk_from_drop, 2),
        fare=fare, fare_str=format_fare(fare),
        pickup_eta=pickup_eta, drop_eta=drop_eta,
        co2=co2,
    )


@bookings_bp.route("/book/<int:route_id>/confirm", methods=["POST"])
@login_required
def confirm_booking(route_id):
    """Confirm and commit booking."""
    if not current_user.profile_complete():
        flash("Please complete your profile before booking.", "warning")
        return redirect(url_for("profiles.edit_profile"))

    preview = session.get("booking_preview")
    if not preview:
        flash("Session expired. Please try again.", "danger")
        return redirect(url_for("bookings.pickup_drop", route_id=route_id))

    passenger_notes = request.form.get("notes", "")

    try:
        booking = book_seat(
            route_id=route_id,
            passenger_user_id=current_user.id,
            pickup_lat=preview["pickup_lat"], pickup_lng=preview["pickup_lng"],
            drop_lat=preview["drop_lat"], drop_lng=preview["drop_lng"],
            src_lat=preview["src_lat"], src_lng=preview["src_lng"],
            dst_lat=preview["dst_lat"], dst_lng=preview["dst_lng"],
            passenger_notes=passenger_notes,
        )
        session.pop("booking_preview", None)
        flash("Booking confirmed!", "success")
        return redirect(url_for("bookings.confirmation", booking_id=booking.id))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("bookings.pickup_drop", route_id=route_id))


@bookings_bp.route("/confirmation/<int:booking_id>")
@login_required
def confirmation(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.passenger_user_id != current_user.id:
        flash("Access denied.", "danger")
        return redirect(url_for("profiles.my_bookings"))
    return render_template("bookings/confirmation.html", booking=booking)


@bookings_bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel(booking_id):
    try:
        cancel_booking(booking_id, current_user.id)
        flash("Booking cancelled. Seat released.", "info")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("profiles.my_bookings"))


@bookings_bp.route("/<int:booking_id>/accept", methods=["POST"])
@login_required
def accept(booking_id):
    try:
        accept_booking(booking_id, current_user.id)
        flash("Booking accepted! Passenger notified.", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("rides.my_routes"))


@bookings_bp.route("/<int:booking_id>/reject", methods=["POST"])
@login_required
def reject(booking_id):
    try:
        reject_booking(booking_id, current_user.id)
        flash("Booking rejected. Seat restored.", "info")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("rides.my_routes"))


@bookings_bp.route("/<int:booking_id>/review", methods=["GET", "POST"])
@login_required
def submit_review(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.passenger_user_id != current_user.id:
        flash("Access denied.", "danger")
        return redirect(url_for("profiles.my_bookings"))
    if booking.review:
        flash("You have already reviewed this trip.", "info")
        return redirect(url_for("profiles.my_bookings"))

    if request.method == "POST":
        rating = int(request.form.get("rating", 5))
        review_text = request.form.get("review_text", "")
        if not (1 <= rating <= 5):
            flash("Rating must be between 1 and 5.", "danger")
        else:
            review = Review(
                booking_id=booking_id,
                reviewer_id=current_user.id,
                reviewee_id=booking.route.rider_user_id,
                rating=rating,
                review_text=review_text,
            )
            db.session.add(review)
            # Update rider average rating
            rider_profile = booking.route.rider.rider_profile
            if rider_profile:
                all_reviews = Review.query.join(Booking).join(Route).filter(
                    Route.rider_user_id == booking.route.rider_user_id
                ).all()
                if all_reviews:
                    rider_profile.rating_avg = sum(r.rating for r in all_reviews) / len(all_reviews)
                    rider_profile.rides_completed += 1
            db.session.commit()
            flash("Review submitted. Thank you!", "success")
            return redirect(url_for("profiles.my_bookings"))

    return render_template("bookings/review.html", booking=booking)
