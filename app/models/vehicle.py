"""Vehicle model."""
from ..extensions import db


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = db.Column(db.String(20), nullable=False)  # car, bike, scooter
    model = db.Column(db.String(100), nullable=False)
    number = db.Column(db.String(20), nullable=False)
    seat_capacity = db.Column(db.Integer, nullable=False, default=1)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Relationships
    user = db.relationship("User", back_populates="vehicles")
    routes = db.relationship("Route", back_populates="vehicle")

    def __repr__(self):
        return f"<Vehicle {self.type} - {self.number}>"
