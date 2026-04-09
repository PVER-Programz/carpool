"""Pytest fixtures for all test modules."""
import pytest
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope="session")
def app():
    """Create a test Flask app with in-memory SQLite."""
    application = create_app("testing")
    with application.app_context():
        _db.create_all()
        yield application
        _db.drop_all()


@pytest.fixture(scope="function")
def db(app):
    """Provide a clean database for each test."""
    with app.app_context():
        yield _db
        _db.session.rollback()


@pytest.fixture(scope="function")
def client(app):
    return app.test_client()


@pytest.fixture(scope="function")
def seed_users(db):
    """Create minimal seed data."""
    from app.models.user import User
    from app.models.rider_profile import RiderProfile

    rider_user = User(email="rider@test.com", name="Test Rider", is_rider=True, phone="9000000001")
    passenger = User(email="pass@test.com", name="Test Passenger", is_rider=False, phone="9000000002")
    db.session.add_all([rider_user, passenger])
    db.session.flush()

    rp = RiderProfile(
        user_id=rider_user.id, vehicle_type="car", vehicle_model="Test Car",
        vehicle_number="KA00ZZ0001", seat_capacity=3,
    )
    db.session.add(rp)
    db.session.commit()
    return {"rider": rider_user, "passenger": passenger}
