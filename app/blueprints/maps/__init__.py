"""Maps blueprint."""
from flask import Blueprint

maps_bp = Blueprint("maps", __name__, url_prefix="/maps", template_folder="../../templates")

from . import routes  # noqa: F401, E402
