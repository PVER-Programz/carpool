"""Unit tests for booking_service.py"""
import json
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch


POLY = [[12.93, 77.62], [12.95, 77.60], [12.97, 77.58], [12.99, 77.56]]


def make_route(db, rider_id, seats=2):
    from app.models.route import Route
    r = Route(
        rider_user_id=rider_id,
        start_address="Start", end_address="End",
        start_lat=12.93, start_lng=77.62,
        end_lat=12.99, end_lng=77.56,
        polyline_json=json.dumps(POLY),
        distance_km=5.0,
        departure_datetime=datetime.now() + timedelta(hours=2),
        vehicle_type="car", seats_total=seats, seats_available=seats,
        price_per_km=5.0, status="active",
    )
    db.session.add(r)
    db.session.commit()
    return r


@pytest.fixture
def route_and_users(db, seed_users):
    rider = seed_users["rider"]
    passenger = seed_users["passenger"]
    route = make_route(db, rider.id, seats=2)
    return route, rider, passenger


class TestBookSeat:
    def test_successful_booking(self, app, route_and_users):
        route, rider, passenger = route_and_users
        with app.app_context():
            with patch("app.services.booking_service.reverse_geocode", return_value="Test Address"):
                from app.services.booking_service import book_seat
                booking = book_seat(
                    route_id=route.id,
                    passenger_user_id=passenger.id,
                    pickup_lat=12.95, pickup_lng=77.60,
                    drop_lat=12.97, drop_lng=77.58,
                    src_lat=12.945, src_lng=77.605,
                    dst_lat=12.975, dst_lng=77.575,
                )
            assert booking.id is not None
            assert booking.status == "confirmed"

            # Seat should be decremented
            from app.models.route import Route
            fresh_route = Route.query.get(route.id)
            assert fresh_route.seats_available == 1

    def test_overbooking_prevention(self, app, route_and_users, db):
        route, rider, passenger = route_and_users
        # Fill all seats first
        route.seats_available = 0
        db.session.commit()
        with app.app_context():
            with patch("app.services.booking_service.reverse_geocode", return_value="Addr"):
                from app.services.booking_service import book_seat
                with pytest.raises(ValueError, match="seat"):
                    book_seat(
                        route_id=route.id,
                        passenger_user_id=passenger.id,
                        pickup_lat=12.95, pickup_lng=77.60,
                        drop_lat=12.97, drop_lng=77.58,
                        src_lat=12.945, src_lng=77.605,
                        dst_lat=12.975, dst_lng=77.575,
                    )

    def test_cancelled_route_cannot_book(self, app, route_and_users, db):
        route, rider, passenger = route_and_users
        route.status = "cancelled"
        db.session.commit()
        with app.app_context():
            from app.services.booking_service import book_seat
            with pytest.raises(ValueError, match="cancelled"):
                book_seat(
                    route_id=route.id,
                    passenger_user_id=passenger.id,
                    pickup_lat=12.95, pickup_lng=77.60,
                    drop_lat=12.97, drop_lng=77.58,
                    src_lat=12.945, src_lng=77.605,
                    dst_lat=12.975, dst_lng=77.575,
                )


class TestCancelBooking:
    def test_cancel_restores_seat(self, app, route_and_users, db):
        route, rider, passenger = route_and_users
        with app.app_context():
            with patch("app.services.booking_service.reverse_geocode", return_value="Addr"):
                from app.services.booking_service import book_seat, cancel_booking
                booking = book_seat(
                    route_id=route.id,
                    passenger_user_id=passenger.id,
                    pickup_lat=12.95, pickup_lng=77.60,
                    drop_lat=12.97, drop_lng=77.58,
                    src_lat=12.945, src_lng=77.605,
                    dst_lat=12.975, dst_lng=77.575,
                )
                seats_after_book = route.seats_available
                cancel_booking(booking.id, passenger.id)

            from app.models.route import Route
            fresh = Route.query.get(route.id)
            assert fresh.seats_available == seats_after_book + 1

    def test_unauthorised_cancel(self, app, route_and_users, db):
        route, rider, passenger = route_and_users
        with app.app_context():
            with patch("app.services.booking_service.reverse_geocode", return_value="Addr"):
                from app.services.booking_service import book_seat, cancel_booking
                booking = book_seat(
                    route_id=route.id,
                    passenger_user_id=passenger.id,
                    pickup_lat=12.95, pickup_lng=77.60,
                    drop_lat=12.97, drop_lng=77.58,
                    src_lat=12.945, src_lng=77.605,
                    dst_lat=12.975, dst_lng=77.575,
                )
                with pytest.raises(ValueError, match="authorized"):
                    cancel_booking(booking.id, rider.id)  # rider tries to cancel passenger's booking
