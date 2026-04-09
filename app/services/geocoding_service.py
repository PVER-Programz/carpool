"""Geocoding service using Nominatim (free, no API key)."""
import requests
from typing import Optional, Tuple
from flask import current_app


def _base_url():
    return current_app.config.get("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org")


def _user_agent():
    return current_app.config.get("NOMINATIM_USER_AGENT", "carpool-app/1.0")


def geocode(address: str) -> Optional[Tuple[float, float]]:
    """
    Convert an address string to (lat, lng) using Nominatim.
    Returns None if geocoding fails.
    """
    try:
        url = f"{_base_url()}/search"
        params = {"q": address, "format": "json", "limit": 1}
        headers = {"User-Agent": _user_agent()}
        resp = requests.get(url, params=params, headers=headers, timeout=5)
        results = resp.json()
        if results:
            return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception:
        pass
    return None


def reverse_geocode(lat: float, lng: float) -> str:
    """
    Convert (lat, lng) to address string.
    Returns a short formatted string or coordinate fallback.
    """
    try:
        url = f"{_base_url()}/reverse"
        params = {"lat": lat, "lon": lng, "format": "json"}
        headers = {"User-Agent": _user_agent()}
        resp = requests.get(url, params=params, headers=headers, timeout=5)
        data = resp.json()
        if "display_name" in data:
            # Shorten to first two parts
            parts = data["display_name"].split(",")
            return ", ".join(p.strip() for p in parts[:3])
    except Exception:
        pass
    return f"{lat:.5f}, {lng:.5f}"
