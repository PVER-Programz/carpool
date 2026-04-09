"""REST API blueprint routes."""
import json
from datetime import datetime
from flask import request, jsonify
from flask_login import login_required, current_user

from . import api_bp
from ...extensions import db
from ...models.route import Route
from ...models.booking import Booking
from ...models.review import Review
from ...services.booking_service import book_seat, cancel_booking
from ...services.scoring_service import score_route, assign_badges
from ...services.fare_service import calculate_fare


def api_error(msg, code=400):
    return jsonify({"error": msg}), code


@api_bp.route("/routes/search")
@login_required
def search_routes():
    """GET /api/routes/search?src_lat=&src_lng=&dst_lat=&dst_lng=&departure_time=&vehicle="""
    try:
        src_lat = float(request.args.get("src_lat"))
        src_lng = float(request.args.get("src_lng"))
        dst_lat = float(request.args.get("dst_lat"))
        dst_lng = float(request.args.get("dst_lng"))
    except (TypeError, ValueError):
        return api_error("Invalid coordinates")

    preferred_vehicle = request.args.get("vehicle", "")
    departure_str = request.args.get("departure_time", "")
    departure_time = None
    if departure_str:
        try:
            departure_time = datetime.fromisoformat(departure_str)
        except ValueError:
            pass

    routes_qs = Route.query.filter_by(status="active").filter(Route.seats_available > 0).all()

    weights = {"pickup_walk": 2.0, "drop_walk": 1.5, "time_diff": 0.5,
               "fare": 0.1, "vehicle_penalty": 5.0, "overlap_penalty": 3.0}
    scored = []
    for route in routes_qs:
        total, breakdown = score_route(route, src_lat, src_lng, dst_lat, dst_lng,
                                       departure_time, preferred_vehicle, weights)
        scored.append((route, total, breakdown))

    scored.sort(key=lambda x: x[1])
    results = []
    for i, (route, sc, bd) in enumerate(scored[:20]):
        results.append({
            "id": route.id,
            "rider_name": route.rider.name,
            "vehicle_type": route.vehicle_type,
            "departure_datetime": route.departure_datetime.isoformat(),
            "seats_available": route.seats_available,
            "price_per_km": route.price_per_km,
            "distance_km": route.distance_km,
            "score": round(sc, 3),
            "score_breakdown": bd,
        })

    return jsonify({"routes": results, "count": len(results)})


@api_bp.route("/routes", methods=["POST"])
@login_required
def create_route():
    """POST /api/routes — create a route."""
    if not current_user.is_rider:
        return api_error("Not a registered rider.", 403)
    data = request.get_json()
    if not data:
        return api_error("No data provided.")
    try:
        route = Route(
            rider_user_id=current_user.id,
            start_address=data["start_address"],
            end_address=data["end_address"],
            start_lat=float(data["start_lat"]),
            start_lng=float(data["start_lng"]),
            end_lat=float(data["end_lat"]),
            end_lng=float(data["end_lng"]),
            polyline_json=json.dumps(data.get("polyline", [])),
            distance_km=float(data.get("distance_km", 0)),
            departure_datetime=datetime.fromisoformat(data["departure_datetime"]),
            vehicle_type=data["vehicle_type"],
            seats_total=int(data.get("seats", 1)),
            seats_available=int(data.get("seats", 1)),
            price_per_km=float(data.get("price_per_km", 5.0)),
            notes=data.get("notes", ""),
        )
        db.session.add(route)
        db.session.commit()
        return jsonify({"id": route.id, "message": "Route created."}), 201
    except (KeyError, ValueError) as e:
        return api_error(str(e))


@api_bp.route("/bookings", methods=["POST"])
@login_required
def create_booking():
    """POST /api/bookings"""
    data = request.get_json()
    if not data:
        return api_error("No data provided.")
    try:
        booking = book_seat(
            route_id=int(data["route_id"]),
            passenger_user_id=current_user.id,
            pickup_lat=float(data["pickup_lat"]), pickup_lng=float(data["pickup_lng"]),
            drop_lat=float(data["drop_lat"]), drop_lng=float(data["drop_lng"]),
            src_lat=float(data.get("src_lat", data["pickup_lat"])),
            src_lng=float(data.get("src_lng", data["pickup_lng"])),
            dst_lat=float(data.get("dst_lat", data["drop_lat"])),
            dst_lng=float(data.get("dst_lng", data["drop_lng"])),
            passenger_notes=data.get("notes", ""),
        )
        return jsonify({"id": booking.id, "fare": booking.fare, "status": booking.status}), 201
    except ValueError as e:
        return api_error(str(e))


@api_bp.route("/bookings", methods=["GET"])
@login_required
def list_bookings():
    """GET /api/bookings — list passenger's bookings."""
    bookings = Booking.query.filter_by(passenger_user_id=current_user.id).order_by(Booking.created_at.desc()).all()
    data = []
    for b in bookings:
        data.append({
            "id": b.id,
            "route_id": b.route_id,
            "status": b.status,
            "fare": b.fare,
            "pickup_address": b.pickup_address,
            "drop_address": b.drop_address,
            "pickup_eta": b.pickup_eta.isoformat() if b.pickup_eta else None,
            "created_at": b.created_at.isoformat(),
        })
    return jsonify({"bookings": data})


@api_bp.route("/bookings/<int:booking_id>", methods=["DELETE"])
@login_required
def cancel_booking_api(booking_id):
    """DELETE /api/bookings/<id>"""
    try:
        cancel_booking(booking_id, current_user.id)
        return jsonify({"message": "Booking cancelled."})
    except ValueError as e:
        return api_error(str(e))


@api_bp.route("/routes/<int:route_id>/passengers")
@login_required
def route_passengers(route_id):
    """GET /api/routes/<id>/passengers — rider sees who booked."""
    route = Route.query.get_or_404(route_id)
    if route.rider_user_id != current_user.id:
        return api_error("Access denied.", 403)
    passengers = []
    for b in route.bookings:
        if b.status == "confirmed":
            passengers.append({
                "booking_id": b.id,
                "passenger_name": b.passenger.name,
                "pickup_address": b.pickup_address,
                "drop_address": b.drop_address,
                "fare": b.fare,
                "pickup_eta": b.pickup_eta.isoformat() if b.pickup_eta else None,
            })
    return jsonify({"passengers": passengers, "seats_available": route.seats_available})


@api_bp.route("/reviews", methods=["POST"])
@login_required
def submit_review():
    """POST /api/reviews"""
    data = request.get_json()
    try:
        booking = Booking.query.get_or_404(int(data["booking_id"]))
        if booking.passenger_user_id != current_user.id:
            return api_error("Access denied.", 403)
        if booking.review:
            return api_error("Already reviewed.")
        review = Review(
            booking_id=booking.id,
            reviewer_id=current_user.id,
            reviewee_id=booking.route.rider_user_id,
            rating=int(data["rating"]),
            review_text=data.get("review_text", ""),
        )
        db.session.add(review)
        db.session.commit()
        return jsonify({"id": review.id, "message": "Review submitted."}), 201
    except (KeyError, ValueError) as e:
        return api_error(str(e))
