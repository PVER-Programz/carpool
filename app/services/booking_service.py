"""Booking service with overbooking prevention."""
from datetime import datetime
from flask import current_app
from ..extensions import db
from ..models.route import Route
from ..models.booking import Booking
from ..models.notification import Notification
from .map_service import (
    nearest_point_on_polyline,
    estimate_walking_distance,
    polyline_segment_distance,
    validate_pickup_drop,
    eta_along_route,
)
from .fare_service import calculate_fare
from .geocoding_service import reverse_geocode


def book_seat(
    route_id: int,
    passenger_user_id: int,
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    src_lat: float,
    src_lng: float,
    dst_lat: float,
    dst_lng: float,
    passenger_notes: str = "",
    seats_requested: int = 1,
) -> Booking:
    """
    Book a seat on a route with overbooking prevention.

    Uses a SELECT FOR UPDATE pattern (SQLite row lock via transaction).

    Raises:
        ValueError: if booking is not possible (full, cancelled, invalid pins).
    """
    # Reload route inside transaction to get fresh seat count
    route = Route.query.with_for_update().get(route_id)
    if route is None:
        raise ValueError("Route not found.")
    if route.status != "active":
        raise ValueError("Cannot book a cancelled or completed route.")
    if route.seats_available < seats_requested:
        raise ValueError(
            f"Only {route.seats_available} seat(s) available. "
            "You can join the waitlist."
        )

    polyline = route.get_polyline()
    valid, msg = validate_pickup_drop(polyline, pickup_lat, pickup_lng, drop_lat, drop_lng)
    if not valid:
        raise ValueError(msg)

    # Calculate distances
    _, _, pickup_idx, pickup_dist = nearest_point_on_polyline(polyline, pickup_lat, pickup_lng)
    _, _, drop_idx, drop_dist = nearest_point_on_polyline(polyline, drop_lat, drop_lng)
    ride_distance_km = polyline_segment_distance(polyline, pickup_idx, drop_idx)
    walk_to_pickup_km = estimate_walking_distance(src_lat, src_lng, pickup_lat, pickup_lng)
    walk_from_drop_km = estimate_walking_distance(drop_lat, drop_lng, dst_lat, dst_lng)
    fare = calculate_fare(ride_distance_km, route.price_per_km)

    # ETA calculations
    speed = current_app.config.get("DEFAULT_SPEED_KMH", 30.0)
    pickup_eta = eta_along_route(polyline, pickup_idx, route.departure_datetime, speed)
    drop_eta = eta_along_route(polyline, drop_idx, route.departure_datetime, speed)

    # Reverse geocode pickup/drop
    pickup_address = reverse_geocode(pickup_lat, pickup_lng)
    drop_address = reverse_geocode(drop_lat, drop_lng)

    booking = Booking(
        route_id=route_id,
        passenger_user_id=passenger_user_id,
        pickup_lat=pickup_lat,
        pickup_lng=pickup_lng,
        pickup_address=pickup_address,
        drop_lat=drop_lat,
        drop_lng=drop_lng,
        drop_address=drop_address,
        ride_distance_km=round(ride_distance_km, 3),
        walk_to_pickup_km=round(walk_to_pickup_km, 3),
        walk_from_drop_km=round(walk_from_drop_km, 3),
        fare=fare,
        pickup_eta=pickup_eta,
        drop_eta=drop_eta,
        status="pending",
        passenger_notes=passenger_notes,
        seats_booked=seats_requested,
    )
    route.seats_available -= seats_requested

    # Notify Rider
    notif = Notification(
        user_id=route.rider_user_id,
        message="New passenger request! Someone wants to join your ride.",
        link=f"/rides/route/{route.id}"
    )
    db.session.add(booking)
    db.session.add(notif)
    db.session.commit()
    return booking

def accept_booking(booking_id: int, rider_user_id: int) -> Booking:
    booking = Booking.query.get(booking_id)
    if not booking or booking.route.rider_user_id != rider_user_id:
        raise ValueError("Not authorized.")
    if booking.status != "pending":
        raise ValueError("Booking is not pending.")
    
    booking.status = "confirmed"
    notif = Notification(
        user_id=booking.passenger_user_id,
        message=f"Your request to join Route #{booking.route.id} was accepted!",
        link="/profiles/my-bookings"
    )
    db.session.add(notif)
    db.session.commit()
    return booking

def reject_booking(booking_id: int, rider_user_id: int) -> Booking:
    booking = Booking.query.get(booking_id)
    if not booking or booking.route.rider_user_id != rider_user_id:
        raise ValueError("Not authorized.")
    if booking.status != "pending":
        raise ValueError("Booking is not pending.")
    
    booking.status = "rejected"
    route = Route.query.with_for_update().get(booking.route_id)
    route.seats_available = min(route.seats_available + booking.seats_booked, route.seats_total)
    
    notif = Notification(
        user_id=booking.passenger_user_id,
        message=f"Your request to join Route #{booking.route.id} was declined.",
        link="/profiles/my-bookings"
    )
    db.session.add(notif)
    db.session.commit()
    return booking


def cancel_booking(booking_id: int, user_id: int) -> Booking:
    """Cancel a booking and restore seats."""
    booking = Booking.query.get(booking_id)
    if booking is None:
        raise ValueError("Booking not found.")
    if booking.passenger_user_id != user_id:
        raise ValueError("Not authorized to cancel this booking.")
    if booking.status == "cancelled":
        raise ValueError("Booking already cancelled.")

    booking.status = "cancelled"
    route = Route.query.with_for_update().get(booking.route_id)
    if route and route.status == "active":
        route.seats_available = min(route.seats_available + booking.seats_booked, route.seats_total)
        
        # Notify Rider
        notif = Notification(
            user_id=route.rider_user_id,
            message=f"A passenger cancelled their booking on Route #{route.id}.",
            link=f"/rides/route/{route.id}"
        )
        db.session.add(notif)

    db.session.commit()
    return booking
