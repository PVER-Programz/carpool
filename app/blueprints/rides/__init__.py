"""Rides blueprint."""
from flask import Blueprint

rides_bp = Blueprint("rides", __name__, url_prefix="/rides", template_folder="../../templates")

from . import routes  # noqa: F401, E402
