"""Unit tests for SQLAlchemy models."""
import json
import pytest
from datetime import datetime, timedelta


class TestUserModel:
    def test_create_user(self, db):
        from app.models.user import User
        u = User(email="test@example.com", name="Test User")
        db.session.add(u)
        db.session.commit()
        assert u.id is not None
        assert not u.is_rider
        assert u.profile_complete() is False

    def test_profile_complete(self, db):
        from app.models.user import User
        u = User(email="p@example.com", name="Full", phone="9999")
        db.session.add(u)
        db.session.commit()
        assert u.profile_complete() is True


class TestRiderProfileModel:
    def test_create_rider_profile(self, db, seed_users):
        rider = seed_users["rider"]
        assert rider.rider_profile is not None
        assert rider.is_rider
        rp = rider.rider_profile
        assert rp.vehicle_type == "car"
        assert rp.seat_capacity == 3


class TestRouteModel:
    def test_create_route(self, db, seed_users):
        from app.models.route import Route
        rider = seed_users["rider"]
        poly = [[12.9, 77.5], [13.0, 77.6]]
        r = Route(
            rider_user_id=rider.id,
            start_address="A", end_address="B",
            start_lat=12.9, start_lng=77.5,
            end_lat=13.0, end_lng=77.6,
            polyline_json=json.dumps(poly),
            distance_km=15.0,
            departure_datetime=datetime.now() + timedelta(hours=1),
            vehicle_type="car",
            seats_total=2, seats_available=2,
            price_per_km=5.0,
        )
        db.session.add(r)
        db.session.commit()
        assert r.id is not None
        assert r.get_polyline() == poly

    def test_polyline_serialization(self, db, seed_users):
        from app.models.route import Route
        rider = seed_users["rider"]
        poly = [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]
        r = Route(
            rider_user_id=rider.id, start_address="X", end_address="Y",
            start_lat=1.0, start_lng=2.0, end_lat=5.0, end_lng=6.0,
            polyline_json=json.dumps(poly), distance_km=5.0,
            departure_datetime=datetime.now() + timedelta(hours=1),
            vehicle_type="bike", seats_total=1, seats_available=1, price_per_km=4.0,
        )
        db.session.add(r)
        db.session.commit()
        loaded = Route.query.get(r.id)
        assert loaded.get_polyline() == poly


class TestBookingModel:
    def test_create_booking(self, db, seed_users):
        from app.models.route import Route
        from app.models.booking import Booking
        rider = seed_users["rider"]
        passenger = seed_users["passenger"]
        r = Route(
            rider_user_id=rider.id, start_address="S", end_address="E",
            start_lat=0.0, start_lng=0.0, end_lat=1.0, end_lng=1.0,
            polyline_json="[[0,0],[1,1]]", distance_km=10.0,
            departure_datetime=datetime.now() + timedelta(hours=1),
            vehicle_type="car", seats_total=2, seats_available=2, price_per_km=5.0,
        )
        db.session.add(r)
        db.session.flush()
        b = Booking(
            route_id=r.id, passenger_user_id=passenger.id,
            pickup_lat=0.2, pickup_lng=0.2, drop_lat=0.8, drop_lng=0.8,
            ride_distance_km=6.0, fare=30.0, status="confirmed",
        )
        db.session.add(b)
        db.session.commit()
        assert b.id is not None
        assert b.route_id == r.id
        assert b.status == "confirmed"
