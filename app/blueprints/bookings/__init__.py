"""Bookings blueprint."""
from flask import Blueprint

bookings_bp = Blueprint("bookings", __name__, url_prefix="/bookings", template_folder="../../templates")

from . import routes  # noqa: F401, E402
