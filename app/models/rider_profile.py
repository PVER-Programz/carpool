"""RiderProfile model."""
from ..extensions import db


class RiderProfile(db.Model):
    __tablename__ = "rider_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    helmet_available = db.Column(db.Boolean, default=False, nullable=False)
    rating_avg = db.Column(db.Float, default=0.0, nullable=False)
    rides_completed = db.Column(db.Integer, default=0, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)

    # Relationships
    user = db.relationship("User", back_populates="rider_profile")

    def __repr__(self):
        return f"<RiderProfile user_id={self.user_id} vehicle={self.vehicle_type}>"
