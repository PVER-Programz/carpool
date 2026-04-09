"""Rides blueprint routes: mode selection, passenger search, rider publish."""
import json
from datetime import datetime
from flask import (
    render_template, redirect, url_for, flash,
    request, current_app, session
)
from flask_login import login_required, current_user

from . import rides_bp
from ...extensions import db
from ...models.route import Route
from ...models.search_request import SearchRequest
from ...models.route_score_log import RouteScoreLog
from ...models.notification import Notification
from ...services.scoring_service import score_route, assign_badges
from ...services.geocoding_service import geocode


@rides_bp.route("/")
@login_required
def index():
    """Mode selection page."""
    return render_template("index.html")


@rides_bp.route("/passenger/search", methods=["GET", "POST"])
@login_required
def passenger_search():
    """Passenger search form."""
    if not current_user.profile_complete():
        flash("Please complete your profile before searching.", "warning")
        return redirect(url_for("profiles.edit_profile"))
    saved_places = current_user.saved_places if current_user.is_authenticated else []
    return render_template("rides/passenger_search.html", saved_places=saved_places)


@rides_bp.route("/passenger/results")
@login_required
def passenger_results():
    """Ranked route results page."""
    args = request.args
    try:
        src_lat = float(args.get("src_lat"))
        src_lng = float(args.get("src_lng"))
        dst_lat = float(args.get("dst_lat"))
        dst_lng = float(args.get("dst_lng"))
    except (TypeError, ValueError):
        flash("Please enter valid source and destination.", "danger")
        return redirect(url_for("rides.passenger_search"))

    src_address = args.get("src_address", "")
    dst_address = args.get("dst_address", "")
    departure_str = args.get("departure_time", "")
    preferred_vehicle = args.get("preferred_vehicle", "")
    max_walk_km = float(args.get("max_walk_km", 2.0))

    departure_time = None
    if departure_str:
        try:
            departure_time = datetime.fromisoformat(departure_str)
        except ValueError:
            pass

    # Log search request
    search_req = SearchRequest(
        user_id=current_user.id,
        source_lat=src_lat,
        source_lng=src_lng,
        source_address=src_address,
        destination_lat=dst_lat,
        destination_lng=dst_lng,
        destination_address=dst_address,
        departure_time=departure_time,
        preferred_vehicle=preferred_vehicle,
        max_walk_km=max_walk_km,
    )
    db.session.add(search_req)
    db.session.commit()

    # Fetch active routes
    routes_qs = Route.query.filter_by(status="active").filter(Route.seats_available > 0)
    if preferred_vehicle:
        routes_qs = routes_qs.filter_by(vehicle_type=preferred_vehicle)
    if departure_time:
        from sqlalchemy import func
        # Filter routes within ±3 hours of desired departure
        from datetime import timedelta
        low = departure_time - timedelta(hours=3)
        high = departure_time + timedelta(hours=3)
        routes_qs = routes_qs.filter(
            Route.departure_datetime >= low,
            Route.departure_datetime <= high,
        )

    candidate_routes = routes_qs.all()

    weights = {
        "pickup_walk": current_app.config.get("SCORE_WEIGHT_PICKUP_WALK", 2.0),
        "drop_walk": current_app.config.get("SCORE_WEIGHT_DROP_WALK", 1.5),
        "time_diff": current_app.config.get("SCORE_WEIGHT_TIME_DIFF", 0.5),
        "fare": current_app.config.get("SCORE_WEIGHT_FARE", 0.1),
        "vehicle_penalty": current_app.config.get("SCORE_WEIGHT_VEHICLE_PENALTY", 5.0),
        "overlap_penalty": current_app.config.get("SCORE_WEIGHT_OVERLAP_PENALTY", 3.0),
    }

    scored = []
    for route in candidate_routes:
        total, breakdown = score_route(
            route, src_lat, src_lng, dst_lat, dst_lng,
            departure_time, preferred_vehicle, weights
        )
        if breakdown.get("walk_to_pickup_km", 999) <= max_walk_km:
            scored.append((route, total, breakdown))

    scored.sort(key=lambda x: x[1])
    scored = scored[:20]  # top 20

    # Persist score logs
    for route, sc, bd in scored:
        log = RouteScoreLog(
            route_id=route.id,
            search_request_id=search_req.id,
            score=sc,
            score_breakdown_json=json.dumps(bd),
        )
        db.session.add(log)
    db.session.commit()

    results = assign_badges(scored)

    session["last_search"] = {
        "src_lat": src_lat, "src_lng": src_lng,
        "dst_lat": dst_lat, "dst_lng": dst_lng,
        "src_address": src_address, "dst_address": dst_address,
        "departure_time": departure_str,
        "preferred_vehicle": preferred_vehicle,
        "max_walk_km": max_walk_km,
    }

    return render_template(
        "rides/route_results.html",
        results=results,
        src_address=src_address,
        dst_address=dst_address,
        count=len(results),
    )


@rides_bp.route("/rider/publish", methods=["GET", "POST"])
@login_required
def rider_publish():
    """Rider route publish form."""
    if not current_user.is_rider:
        flash("Register as a rider first.", "warning")
        return redirect(url_for("profiles.register_rider"))
    if not current_user.rider_profile:
        flash("Complete your rider profile first.", "warning")
        return redirect(url_for("profiles.register_rider"))

    if request.method == "POST":
        form = request.form
        try:
            start_lat = float(form.get("start_lat"))
            start_lng = float(form.get("start_lng"))
            end_lat = float(form.get("end_lat"))
            end_lng = float(form.get("end_lng"))
            polyline_raw = form.get("polyline_json", "[]")
            polyline_data = json.loads(polyline_raw)
            distance_km = float(form.get("distance_km", 0))
            departure_str = form.get("departure_datetime")
            departure_dt = datetime.fromisoformat(departure_str)
            seats = int(form.get("seats_available", 1))
            price_per_km = float(form.get("price_per_km", 5.0))
            notes = form.get("notes", "")

            # Vehicle validation
            try:
                vehicle_id = int(form.get("vehicle_id"))
                user_vehicle = next((v for v in current_user.vehicles if v.id == vehicle_id), None)
            except (TypeError, ValueError):
                user_vehicle = None

            if not user_vehicle:
                flash("Please select a valid vehicle.", "danger")
                return render_template("rides/rider_publish.html")

            if not polyline_data or len(polyline_data) < 2:
                flash("Please draw a route on the map first.", "danger")
                return render_template("rides/rider_publish.html")

            route = Route(
                rider_user_id=current_user.id,
                start_address=form.get("start_address", ""),
                end_address=form.get("end_address", ""),
                start_lat=start_lat,
                start_lng=start_lng,
                end_lat=end_lat,
                end_lng=end_lng,
                polyline_json=polyline_raw,
                distance_km=distance_km,
                departure_datetime=departure_dt,
                vehicle_type=user_vehicle.type,
                vehicle_id=user_vehicle.id,
                seats_total=seats,
                seats_available=seats,
                price_per_km=price_per_km,
                notes=notes,
            )
            db.session.add(route)
            db.session.commit()
            flash("Route published successfully!", "success")
            return redirect(url_for("rides.my_routes"))
        except Exception as e:
            flash(f"Error publishing route: {e}", "danger")

    return render_template("rides/rider_publish.html")


@rides_bp.route("/rider/my-routes")
@login_required
def my_routes():
    if not current_user.is_rider:
        flash("You are not registered as a rider.", "warning")
        return redirect(url_for("rides.index"))
    routes = (
        Route.query
        .filter_by(rider_user_id=current_user.id)
        .order_by(Route.departure_datetime.desc())
        .all()
    )
    return render_template("rides/my_routes.html", routes=routes)


@rides_bp.route("/route/<int:route_id>")
@login_required
def route_detail(route_id):
    route = Route.query.get_or_404(route_id)
    return render_template("rides/route_detail.html", route=route)


@rides_bp.route("/route/<int:route_id>/cancel", methods=["POST"])
@login_required
def cancel_route(route_id):
    route = Route.query.get_or_404(route_id)
    if route.rider_user_id != current_user.id:
        flash("Not authorized.", "danger")
        return redirect(url_for("rides.my_routes"))
    route.status = "cancelled"
    
    # Notify all passengers
    for booking in route.bookings:
        if booking.status in ["confirmed", "pending"]:
            booking.status = "cancelled"
            notif = Notification(
                user_id=booking.passenger_user_id,
                message=f"Route #{route.id} was cancelled by the rider. Your booking is cancelled.",
                link="/profiles/my-bookings"
            )
            db.session.add(notif)
            
    db.session.commit()
    flash("Route cancelled.", "info")
    return redirect(url_for("rides.my_routes"))
