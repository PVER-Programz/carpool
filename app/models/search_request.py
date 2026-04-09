"""SearchRequest model."""
from datetime import datetime
from ..extensions import db


class SearchRequest(db.Model):
    __tablename__ = "search_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_lat = db.Column(db.Float, nullable=False)
    source_lng = db.Column(db.Float, nullable=False)
    source_address = db.Column(db.Text, nullable=True)
    destination_lat = db.Column(db.Float, nullable=False)
    destination_lng = db.Column(db.Float, nullable=False)
    destination_address = db.Column(db.Text, nullable=True)
    departure_time = db.Column(db.DateTime, nullable=True)
    arrival_time = db.Column(db.DateTime, nullable=True)
    preferred_vehicle = db.Column(db.String(20), nullable=True)
    max_walk_km = db.Column(db.Float, default=2.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="search_requests")

    def __repr__(self):
        return f"<SearchRequest user={self.user_id}>"
