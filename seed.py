"""Seed script: populate the database with demo users, riders, routes, and bookings."""
import json
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.rider_profile import RiderProfile
from app.models.route import Route
from app.models.booking import Booking
from app.models.review import Review
from app.models.vehicle import Vehicle
from app.models.notification import Notification
from app.models.saved_place import SavedPlace
from app.services.map_service import haversine

app = create_app("development")


# Sample polyline: Koramangala → MG Road, Bangalore (simplified)
KOR_MG_POLYLINE = [
    [12.9352, 77.6245], [12.9370, 77.6210], [12.9400, 77.6190],
    [12.9430, 77.6150], [12.9470, 77.6120], [12.9510, 77.6090],
    [12.9550, 77.6050], [12.9580, 77.6020], [12.9610, 77.6000],
    [12.9650, 77.5980], [12.9700, 77.5970], [12.9716, 77.5946],
]

# HSR Layout → Airport (simplified)
HSR_AIRPORT_POLY = [
    [12.9121, 77.6446], [12.9200, 77.6350], [12.9300, 77.6200],
    [12.9400, 77.6100], [12.9500, 77.5980], [12.9600, 77.5900],
    [12.9700, 77.5800], [12.9800, 77.5700], [12.9900, 77.5600],
    [13.0000, 77.5500], [13.0100, 77.5400], [13.0200, 77.5300],
    [13.0700, 77.5000],
]

# Whitefield → Electronic City
WF_EC_POLY = [
    [12.9698, 77.7499], [12.9600, 77.7200], [12.9500, 77.7000],
    [12.9400, 77.6800], [12.9300, 77.6600], [12.9200, 77.6400],
    [12.9100, 77.6200], [12.9000, 77.6000], [12.8900, 77.5800],
    [12.8800, 77.5600], [12.8700, 77.5300],
]


def total_dist(poly):
    total = 0
    for i in range(len(poly) - 1):
        total += haversine(poly[i][0], poly[i][1], poly[i+1][0], poly[i+1][1])
    return round(total, 2)


def seed():
    with app.app_context():
        # Drop and recreate
        db.drop_all()
        db.create_all()
        print("Database tables created.")

        # === Demo Users ===
        admin = User(
            email="admin@carpoolgo.dev", name="Admin User",
            profile_pic="", is_admin=True, is_rider=False, phone="9000000000"
        )
        alice = User(
            email="alice@demo.dev", name="Alice Sharma",
            profile_pic="https://api.dicebear.com/7.x/avataaars/svg?seed=alice",
            phone="9876543210", telegram_id="alice_sharma", is_rider=True
        )
        bob = User(
            email="bob@demo.dev", name="Bob Kumar",
            profile_pic="https://api.dicebear.com/7.x/avataaars/svg?seed=bob",
            phone="9123456780", telegram_id="bob_k", is_rider=True
        )
        carol = User(
            email="carol@demo.dev", name="Carol Nair",
            profile_pic="https://api.dicebear.com/7.x/avataaars/svg?seed=carol",
            phone="9988776655", telegram_id="carol_nair", is_rider=True
        )
        dave = User(
            email="dave@demo.dev", name="Dave Patel",
            profile_pic="https://api.dicebear.com/7.x/avataaars/svg?seed=dave",
            phone="9845671230", is_rider=False
        )
        eve = User(
            email="eve@demo.dev", name="Eve Reddy",
            profile_pic="https://api.dicebear.com/7.x/avataaars/svg?seed=eve",
            phone="9731234560", is_rider=False
        )

        db.session.add_all([admin, alice, bob, carol, dave, eve])
        db.session.flush()
        print("Users created.")

        # === Rider Profiles & Vehicles ===
        alice_rp = RiderProfile(
            user_id=alice.id, helmet_available=False, rating_avg=4.7, rides_completed=42, is_verified=True
        )
        alice_v = Vehicle(user_id=alice.id, type="car", model="Honda City", number="KA05AA1234", seat_capacity=3)

        bob_rp = RiderProfile(
            user_id=bob.id, helmet_available=True, rating_avg=4.5, rides_completed=28, is_verified=False
        )
        bob_v = Vehicle(user_id=bob.id, type="bike", model="Royal Enfield Meteor", number="KA01XY5678", seat_capacity=1)

        carol_rp = RiderProfile(
            user_id=carol.id, helmet_available=True, rating_avg=4.9, rides_completed=65, is_verified=True
        )
        carol_v = Vehicle(user_id=carol.id, type="scooter", model="Honda Activa", number="KA02MN9012", seat_capacity=1)

        db.session.add_all([alice_rp, bob_rp, carol_rp, alice_v, bob_v, carol_v])
        db.session.flush()
        print("Rider profiles and vehicles created.")

        # === Routes ===
        now = datetime.now()

        r1 = Route(
            rider_user_id=alice.id,
            start_address="Koramangala 5th Block, Bangalore",
            end_address="MG Road Metro Station, Bangalore",
            start_lat=12.9352, start_lng=77.6245,
            end_lat=12.9716, end_lng=77.5946,
            polyline_json=json.dumps(KOR_MG_POLYLINE),
            distance_km=total_dist(KOR_MG_POLYLINE),
            departure_datetime=now + timedelta(hours=2),
            vehicle_type="car", vehicle_id=alice_v.id, seats_total=3, seats_available=2,
            price_per_km=6.0, status="active",
            notes="AC car, music OK"
        )
        r2 = Route(
            rider_user_id=bob.id,
            start_address="HSR Layout Sector 2, Bangalore",
            end_address="Kempegowda International Airport",
            start_lat=12.9121, start_lng=77.6446,
            end_lat=13.0700, end_lng=77.5000,
            polyline_json=json.dumps(HSR_AIRPORT_POLY),
            distance_km=total_dist(HSR_AIRPORT_POLY),
            departure_datetime=now + timedelta(hours=4),
            vehicle_type="bike", vehicle_id=bob_v.id, seats_total=1, seats_available=1,
            price_per_km=4.0, status="active",
            notes="Helmet available, light luggage only"
        )
        r3 = Route(
            rider_user_id=carol.id,
            start_address="Whitefield ITPL Gate, Bangalore",
            end_address="Electronic City Phase 1",
            start_lat=12.9698, start_lng=77.7499,
            end_lat=12.8700, end_lng=77.5300,
            polyline_json=json.dumps(WF_EC_POLY),
            distance_km=total_dist(WF_EC_POLY),
            departure_datetime=now + timedelta(hours=1),
            vehicle_type="scooter", vehicle_id=carol_v.id, seats_total=1, seats_available=1,
            price_per_km=5.0, status="active",
            notes="Daily route"
        )
        # A past route for history
        r4 = Route(
            rider_user_id=alice.id,
            start_address="Koramangala 5th Block, Bangalore",
            end_address="MG Road Metro Station, Bangalore",
            start_lat=12.9352, start_lng=77.6245,
            end_lat=12.9716, end_lng=77.5946,
            polyline_json=json.dumps(KOR_MG_POLYLINE),
            distance_km=total_dist(KOR_MG_POLYLINE),
            departure_datetime=now - timedelta(days=2),
            vehicle_type="car", vehicle_id=alice_v.id, seats_total=3, seats_available=0,
            price_per_km=6.0, status="completed"
        )

        db.session.add_all([r1, r2, r3, r4])
        db.session.flush()
        print("Routes created.")

        # === Bookings ===
        # Dave books r1 (koramangala → MG Road)
        b1 = Booking(
            route_id=r1.id, passenger_user_id=dave.id,
            pickup_lat=12.9420, pickup_lng=77.6160,
            pickup_address="Koramangala 7th Block Bus Stop",
            drop_lat=12.9700, drop_lng=77.5970,
            drop_address="Trinity Circle",
            ride_distance_km=3.8, walk_to_pickup_km=0.3, walk_from_drop_km=0.2,
            fare=22.8, status="confirmed",
            pickup_eta=now + timedelta(hours=2, minutes=5),
            drop_eta=now + timedelta(hours=2, minutes=20),
        )
        r1.seats_available -= 1

        # A completed booking on r4 by Dave
        b2 = Booking(
            route_id=r4.id, passenger_user_id=dave.id,
            pickup_lat=12.9420, pickup_lng=77.6160,
            pickup_address="Koramangala 7th Block",
            drop_lat=12.9700, drop_lng=77.5970,
            drop_address="Trinity Circle",
            ride_distance_km=3.8, walk_to_pickup_km=0.3, walk_from_drop_km=0.2,
            fare=22.8, status="completed",
            pickup_eta=now - timedelta(days=2, hours=-2),
            drop_eta=now - timedelta(days=2, hours=-2, minutes=-15),
        )
        db.session.add_all([b1, b2])
        db.session.flush()

        # Review for completed booking
        rev = Review(
            booking_id=b2.id, reviewer_id=dave.id, reviewee_id=alice.id,
            rating=5, review_text="Great ride! Very punctual and friendly."
        )
        db.session.add(rev)

        # === Saved Places ===
        sp1 = SavedPlace(user_id=dave.id, label="Home", address="Koramangala 4th Block", lat=12.9352, lng=77.6245)
        sp2 = SavedPlace(user_id=dave.id, label="Office", address="MG Road", lat=12.9716, lng=77.5946)
        db.session.add_all([sp1, sp2])

        db.session.commit()
        print("Bookings, reviews, and saved places created.")
        print("\nSeed complete! Demo users:")
        for u in [admin, alice, bob, carol, dave, eve]:
            role = "[Admin]" if u.is_admin else ("[Rider]" if u.is_rider else "[Passenger]")
            print(f"  ID={u.id} | {u.name} | {role} | {u.email}")
        print("\nRun: python run.py    ->    http://localhost:5000")
        print("Login page will show all demo users for quick login (DEV_MODE=true)")


if __name__ == "__main__":
    seed()
