"""Map service: pure Python geo calculations (no external API needed)."""
import math
from datetime import datetime, timedelta
from typing import Tuple, List, Optional


def haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return great-circle distance in km between two coordinate pairs."""
    R = 6371.0  # Earth radius km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def nearest_point_on_polyline(
    polyline: List[List[float]],
    lat: float,
    lng: float,
) -> Tuple[float, float, int, float]:
    """
    Find the nearest point on a polyline to the given coordinate.

    Args:
        polyline: list of [lat, lng] pairs
        lat, lng: query coordinate

    Returns:
        (nearest_lat, nearest_lng, segment_index, distance_km)
    """
    if not polyline:
        return lat, lng, 0, 0.0

    best_lat, best_lng, best_index, best_dist = polyline[0][0], polyline[0][1], 0, float("inf")

    for i, (p_lat, p_lng) in enumerate(polyline):
        d = haversine(lat, lng, p_lat, p_lng)
        if d < best_dist:
            best_dist = d
            best_lat, best_lng = p_lat, p_lng
            best_index = i

    return best_lat, best_lng, best_index, best_dist


def polyline_segment_distance(polyline: List[List[float]], start_idx: int, end_idx: int) -> float:
    """Sum of haversine distances along polyline from start_idx to end_idx (inclusive)."""
    if start_idx >= end_idx:
        return 0.0
    total = 0.0
    for i in range(start_idx, min(end_idx, len(polyline) - 1)):
        total += haversine(polyline[i][0], polyline[i][1], polyline[i + 1][0], polyline[i + 1][1])
    return total


def eta_along_route(
    polyline: List[List[float]],
    point_index: int,
    departure_time: datetime,
    speed_kmh: float = 30.0,
) -> Optional[datetime]:
    """
    Estimate time to reach a point along the route from the start.

    Args:
        polyline: route geometry
        point_index: index in polyline of the target point
        departure_time: when the rider departs the start point
        speed_kmh: assumed average speed (default 30 km/h)

    Returns:
        Estimated datetime when rider reaches point_index
    """
    if not polyline or point_index <= 0:
        return departure_time

    distance = polyline_segment_distance(polyline, 0, point_index)
    if speed_kmh <= 0:
        return departure_time

    minutes = (distance / speed_kmh) * 60
    return departure_time + timedelta(minutes=minutes)


def validate_pickup_drop(
    polyline: List[List[float]],
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
) -> Tuple[bool, str]:
    """
    Validate that pickup comes before drop on the route.

    Returns:
        (valid: bool, message: str)
    """
    if not polyline:
        return False, "Route has no geometry."

    _, _, pickup_idx, pickup_dist = nearest_point_on_polyline(polyline, pickup_lat, pickup_lng)
    _, _, drop_idx, drop_dist = nearest_point_on_polyline(polyline, drop_lat, drop_lng)

    if pickup_idx >= drop_idx:
        return False, "Drop point must be after pickup point along the route."
    if pickup_dist > 1.0:
        return False, "Pickup point is too far from the route (>1km)."
    if drop_dist > 1.0:
        return False, "Drop point is too far from the route (>1km)."
    return True, "OK"


def estimate_walking_distance(
    from_lat: float, from_lng: float,
    to_lat: float, to_lng: float,
) -> float:
    """Estimate walking distance using a straight-line factor (×1.3 for road offset)."""
    return haversine(from_lat, from_lng, to_lat, to_lng) * 1.3


def polyline_total_distance(polyline: List[List[float]]) -> float:
    """Total distance along a polyline in km."""
    return polyline_segment_distance(polyline, 0, len(polyline) - 1)


def bearing(lat1, lng1, lat2, lng2) -> float:
    """Compass bearing from point1 to point2 in degrees [0, 360)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lng2 - lng1)
    x = math.sin(dlam) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def direction_compatibility(
    route_polyline: List[List[float]],
    src_lat: float, src_lng: float,
    dst_lat: float, dst_lng: float,
) -> float:
    """
    Returns a penalty score [0, 1] for how much the passenger's travel direction
    diverges from the route's overall direction. 0 = perfect match, 1 = opposite direction.
    """
    if len(route_polyline) < 2:
        return 0.0
    route_bearing = bearing(
        route_polyline[0][0], route_polyline[0][1],
        route_polyline[-1][0], route_polyline[-1][1],
    )
    passenger_bearing = bearing(src_lat, src_lng, dst_lat, dst_lng)
    diff = abs(route_bearing - passenger_bearing)
    if diff > 180:
        diff = 360 - diff
    return diff / 180.0  # 0 = same direction, 1 = opposite
