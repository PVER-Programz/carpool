"""Maps blueprint routes: proxy geocoding, OSRM routing, and snap-to-route."""
import json
import requests
from flask import request, jsonify, current_app
from flask_login import login_required

from . import maps_bp
from ...services.map_service import nearest_point_on_polyline
from ...services.geocoding_service import geocode, reverse_geocode


@maps_bp.route("/geocode")
@login_required
def geocode_address():
    address = request.args.get("q", "").strip()
    if not address:
        return jsonify({"error": "Missing query"}), 400
    result = geocode(address)
    if not result:
        return jsonify({"error": "Geocoding failed"}), 404
    lat, lng = result
    return jsonify({"lat": lat, "lng": lng, "address": address})


@maps_bp.route("/reverse-geocode")
@login_required
def reverse_geocode_point():
    try:
        lat = float(request.args.get("lat"))
        lng = float(request.args.get("lng"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid coordinates"}), 400
    address = reverse_geocode(lat, lng)
    return jsonify({"address": address})


@maps_bp.route("/route-geometry")
@login_required
def route_geometry():
    """Fetch driving route geometry from OSRM between two points."""
    try:
        src_lat = float(request.args.get("src_lat"))
        src_lng = float(request.args.get("src_lng"))
        dst_lat = float(request.args.get("dst_lat"))
        dst_lng = float(request.args.get("dst_lng"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid coordinates"}), 400

    osrm_url = current_app.config.get("OSRM_BASE_URL", "https://router.project-osrm.org")
    coords = f"{src_lng},{src_lat};{dst_lng},{dst_lat}"
    url = f"{osrm_url}/route/v1/driving/{coords}?overview=full&geometries=geojson"

    try:
        resp = requests.get(url, timeout=10)
        data = resp.json()
        if data.get("code") != "Ok":
            return jsonify({"error": "OSRM request failed", "detail": data}), 502
        geometry = data["routes"][0]["geometry"]["coordinates"]
        # OSRM returns [lng, lat], convert to [lat, lng]
        polyline = [[pt[1], pt[0]] for pt in geometry]
        distance_m = data["routes"][0]["distance"]
        return jsonify({"polyline": polyline, "distance_km": round(distance_m / 1000, 2)})
    except Exception as e:
        return jsonify({"error": str(e)}), 502


@maps_bp.route("/snap-to-route", methods=["POST"])
@login_required
def snap_to_route():
    """Snap a lat/lng to the nearest point on a polyline."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data"}), 400
    try:
        lat = float(data["lat"])
        lng = float(data["lng"])
        polyline = data["polyline"]  # list of [lat, lng]
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid input"}), 400

    snapped_lat, snapped_lng, idx, dist_km = nearest_point_on_polyline(polyline, lat, lng)
    return jsonify({
        "lat": snapped_lat,
        "lng": snapped_lng,
        "index": idx,
        "distance_km": round(dist_km, 4),
    })
