"""Booking model."""
from datetime import datetime
from ..extensions import db


class Booking(db.Model):
    __tablename__ = "bookings"
    __table_args__ = (
        db.Index("ix_bookings_route", "route_id"),
        db.Index("ix_bookings_passenger", "passenger_user_id"),
        db.Index("ix_bookings_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    passenger_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Pickup / drop coordinates (on the route polyline)
    pickup_lat = db.Column(db.Float, nullable=False)
    pickup_lng = db.Column(db.Float, nullable=False)
    pickup_address = db.Column(db.Text, nullable=True)
    drop_lat = db.Column(db.Float, nullable=False)
    drop_lng = db.Column(db.Float, nullable=False)
    drop_address = db.Column(db.Text, nullable=True)

    # Distances
    ride_distance_km = db.Column(db.Float, nullable=False, default=0.0)
    walk_to_pickup_km = db.Column(db.Float, nullable=False, default=0.0)
    walk_from_drop_km = db.Column(db.Float, nullable=False, default=0.0)

    # Fare & timing
    fare = db.Column(db.Float, nullable=False, default=0.0)
    pickup_eta = db.Column(db.DateTime, nullable=True)
    drop_eta = db.Column(db.DateTime, nullable=True)

    # Status: pending, confirmed, rejected, cancelled, completed
    status = db.Column(db.String(20), nullable=False, default="pending")

    # Passenger notes
    passenger_notes = db.Column(db.Text, nullable=True)
    seats_booked = db.Column(db.Integer, nullable=False, default=1)

    # Waitlist
    is_waitlisted = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    route = db.relationship("Route", back_populates="bookings")
    passenger = db.relationship("User", back_populates="bookings", foreign_keys=[passenger_user_id])
    review = db.relationship("Review", back_populates="booking", uselist=False, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Booking {self.id} route={self.route_id} passenger={self.passenger_user_id}>"
