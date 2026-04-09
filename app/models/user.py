"""User model."""
from datetime import datetime
from flask_login import UserMixin
from ..extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    google_id = db.Column(db.String(128), unique=True, nullable=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    profile_pic = db.Column(db.Text, nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    telegram_id = db.Column(db.String(100), nullable=True)
    is_rider = db.Column(db.Boolean, default=False, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    rider_profile = db.relationship("RiderProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    routes = db.relationship("Route", back_populates="rider", foreign_keys="Route.rider_user_id", cascade="all, delete-orphan")
    bookings = db.relationship("Booking", back_populates="passenger", foreign_keys="Booking.passenger_user_id", cascade="all, delete-orphan")
    search_requests = db.relationship("SearchRequest", back_populates="user", cascade="all, delete-orphan")
    saved_places = db.relationship("SavedPlace", back_populates="user", cascade="all, delete-orphan")
    vehicles = db.relationship("Vehicle", back_populates="user", cascade="all, delete-orphan")
    notifications = db.relationship("Notification", back_populates="user", cascade="all, delete-orphan")

    def profile_complete(self) -> bool:
        """Check if the user has completed basic profile info."""
        return bool(self.phone and self.name)

    def __repr__(self):
        return f"<User {self.email}>"
