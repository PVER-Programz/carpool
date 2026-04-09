"""Configuration classes for the Carpool app."""
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-prod")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
    BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")

    DEV_MODE = os.getenv("DEV_MODE", "true").lower() == "true"

    # Route scoring weights (tune as needed)
    SCORE_WEIGHT_PICKUP_WALK = 2.0       # per km walking to pickup
    SCORE_WEIGHT_DROP_WALK = 1.5         # per km walking after drop
    SCORE_WEIGHT_TIME_DIFF = 0.5         # per minute timing difference
    SCORE_WEIGHT_FARE = 0.1              # per rupee fare
    SCORE_WEIGHT_VEHICLE_PENALTY = 5.0   # if preferred vehicle doesn't match
    SCORE_WEIGHT_OVERLAP_PENALTY = 3.0   # route direction mismatch

    # Booking / seat lock settings
    SEAT_LOCK_MINUTES = 10
    MAX_WALKING_KM_DEFAULT = 2.0

    # Nominatim settings
    NOMINATIM_USER_AGENT = "carpool-app/1.0"
    NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org"

    # OSRM (free public instance)
    OSRM_BASE_URL = "https://router.project-osrm.org"


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'carpool.db')}"
    )


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    DEV_MODE = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'carpool.db')}"
    )


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
