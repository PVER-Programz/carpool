"""Profiles blueprint."""
from flask import Blueprint

profiles_bp = Blueprint("profiles", __name__, url_prefix="/profiles", template_folder="../../templates")

from . import routes  # noqa: F401, E402
