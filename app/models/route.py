"""Route model."""
import json
from datetime import datetime
from ..extensions import db


class Route(db.Model):
    __tablename__ = "routes"
    __table_args__ = (
        db.Index("ix_routes_departure", "departure_datetime"),
        db.Index("ix_routes_status", "status"),
        db.Index("ix_routes_vehicle", "vehicle_type"),
    )

    id = db.Column(db.Integer, primary_key=True)
    rider_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)

    # Location info
    start_address = db.Column(db.Text, nullable=False)
    end_address = db.Column(db.Text, nullable=False)
    start_lat = db.Column(db.Float, nullable=False)
    start_lng = db.Column(db.Float, nullable=False)
    end_lat = db.Column(db.Float, nullable=False)
    end_lng = db.Column(db.Float, nullable=False)

    # Route geometry: JSON array of [lat, lng] pairs
    polyline_json = db.Column(db.Text, nullable=False, default="[]")
    distance_km = db.Column(db.Float, nullable=False, default=0.0)

    # Timing
    departure_datetime = db.Column(db.DateTime, nullable=False)
    estimated_arrival = db.Column(db.DateTime, nullable=True)

    # Vehicle & seats
    vehicle_type = db.Column(db.String(20), nullable=False)  # car, bike, scooter
    seats_total = db.Column(db.Integer, nullable=False, default=1)
    seats_available = db.Column(db.Integer, nullable=False, default=1)
    price_per_km = db.Column(db.Float, nullable=False, default=0.0)

    # Extra
    notes = db.Column(db.Text, nullable=True)
    is_recurring = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active")  # active, completed, cancelled

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    rider = db.relationship("User", back_populates="routes", foreign_keys=[rider_user_id])
    vehicle = db.relationship("Vehicle", back_populates="routes", foreign_keys=[vehicle_id])
    bookings = db.relationship("Booking", back_populates="route", cascade="all, delete-orphan")
    score_logs = db.relationship("RouteScoreLog", back_populates="route", cascade="all, delete-orphan")

    def get_polyline(self) -> list:
        """Deserialize polyline JSON to list of [lat, lng] pairs."""
        try:
            return json.loads(self.polyline_json)
        except Exception:
            return []

    def set_polyline(self, coords: list):
        """Serialize list of [lat, lng] pairs to JSON string."""
        self.polyline_json = json.dumps(coords)

    def __repr__(self):
        return f"<Route {self.id}: {self.start_address} → {self.end_address}>"
