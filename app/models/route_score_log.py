"""RouteScoreLog model."""
import json
from datetime import datetime
from ..extensions import db


class RouteScoreLog(db.Model):
    __tablename__ = "route_score_logs"

    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    search_request_id = db.Column(db.Integer, db.ForeignKey("search_requests.id", ondelete="SET NULL"), nullable=True)
    score = db.Column(db.Float, nullable=False)
    score_breakdown_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    route = db.relationship("Route", back_populates="score_logs")

    def get_breakdown(self) -> dict:
        try:
            return json.loads(self.score_breakdown_json)
        except Exception:
            return {}

    def __repr__(self):
        return f"<RouteScoreLog route={self.route_id} score={self.score}>"
