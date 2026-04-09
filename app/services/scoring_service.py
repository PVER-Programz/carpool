"""Route scoring service."""
import json
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

from .map_service import (
    nearest_point_on_polyline,
    estimate_walking_distance,
    polyline_segment_distance,
    direction_compatibility,
)


def score_route(
    route,
    src_lat: float, src_lng: float,
    dst_lat: float, dst_lng: float,
    departure_time: Optional[datetime],
    preferred_vehicle: str,
    weights: Dict[str, float],
) -> Tuple[float, Dict[str, Any]]:
    """
    Score a single route for a passenger's search request.
    Lower score = better.

    Args:
        route: Route ORM object
        src_lat/src_lng: passenger origin
        dst_lat/dst_lng: passenger destination
        departure_time: desired departure time
        preferred_vehicle: 'car', 'bike', 'scooter', or ''
        weights: scoring weight dict from app config

    Returns:
        (total_score, breakdown_dict)
    """
    polyline = route.get_polyline()
    breakdown: Dict[str, float] = {}

    # 1. Pickup walking distance
    _, _, _, pickup_walk_km = nearest_point_on_polyline(polyline, src_lat, src_lng)
    walk_to_pickup_km = estimate_walking_distance(src_lat, src_lng, src_lat, src_lng)  # approx
    # More accurate: distance from src to nearest polyline point
    _, _, pickup_idx, pickup_dist = nearest_point_on_polyline(polyline, src_lat, src_lng)
    walk_to_pickup_km = pickup_dist * 1.3
    breakdown["walk_to_pickup_km"] = round(walk_to_pickup_km, 3)

    # 2. Drop walking distance
    _, _, drop_idx, drop_dist = nearest_point_on_polyline(polyline, dst_lat, dst_lng)
    walk_from_drop_km = drop_dist * 1.3
    breakdown["walk_from_drop_km"] = round(walk_from_drop_km, 3)

    # 3. Validate ordering (pickup must come before drop)
    if pickup_idx >= drop_idx:
        # Route goes wrong direction for passenger — high penalty
        breakdown["direction_penalty"] = 50.0
        total = 999.0 + pickup_idx
        return total, breakdown

    # 4. Ride segment distance
    ride_distance_km = polyline_segment_distance(polyline, pickup_idx, drop_idx)
    breakdown["ride_distance_km"] = round(ride_distance_km, 3)

    # 5. Fare estimate
    fare = ride_distance_km * route.price_per_km
    breakdown["fare_estimate"] = round(fare, 2)

    # 6. Time compatibility
    time_diff_minutes = 0.0
    if departure_time and route.departure_datetime:
        diff = abs((route.departure_datetime - departure_time).total_seconds() / 60)
        time_diff_minutes = min(diff, 120)  # cap at 120 min for scoring
    breakdown["time_diff_minutes"] = round(time_diff_minutes, 1)

    # 7. Vehicle preference penalty
    vehicle_penalty = 0.0
    if preferred_vehicle and preferred_vehicle != route.vehicle_type:
        vehicle_penalty = 1.0
    breakdown["vehicle_match"] = preferred_vehicle == route.vehicle_type

    # 8. Direction / overlap quality
    overlap_penalty = direction_compatibility(polyline, src_lat, src_lng, dst_lat, dst_lng)
    breakdown["overlap_penalty"] = round(overlap_penalty, 3)

    # 9. Seat availability
    seats_ok = route.seats_available > 0
    seat_penalty = 0.0 if seats_ok else 100.0
    breakdown["seats_available"] = route.seats_available

    # Composite score
    w = weights
    total = (
        w.get("pickup_walk", 2.0) * walk_to_pickup_km
        + w.get("drop_walk", 1.5) * walk_from_drop_km
        + w.get("time_diff", 0.5) * time_diff_minutes
        + w.get("fare", 0.1) * fare
        + w.get("vehicle_penalty", 5.0) * vehicle_penalty
        + w.get("overlap_penalty", 3.0) * overlap_penalty
        + seat_penalty
    )
    breakdown["total_score"] = round(total, 3)

    return total, breakdown


def assign_badges(scored_routes: List[Tuple[Any, float, Dict]]) -> List[Dict]:
    """
    Assign badges to rated routes.

    Args:
        scored_routes: list of (route, score, breakdown) tuples, sorted best-first.

    Returns:
        list of dicts: {route, score, breakdown, badges}
    """
    if not scored_routes:
        return []

    results = []
    for i, (route, score, breakdown) in enumerate(scored_routes):
        badges = []
        if i == 0:
            badges.append("best_route")
        results.append({
            "route": route,
            "score": score,
            "breakdown": breakdown,
            "badges": badges,
        })

    # Closest pickup
    min_pickup = min(results, key=lambda r: r["breakdown"].get("walk_to_pickup_km", 999))
    min_pickup["badges"].append("closest_pickup")

    # Closest drop
    min_drop = min(results, key=lambda r: r["breakdown"].get("walk_from_drop_km", 999))
    min_drop["badges"].append("closest_drop")

    # Cheapest
    min_fare = min(results, key=lambda r: r["breakdown"].get("fare_estimate", 999))
    min_fare["badges"].append("cheapest")

    # Vehicle match
    for r in results:
        if r["breakdown"].get("vehicle_match"):
            r["badges"].append("preferred_vehicle")

    # Fastest (least time_diff)
    min_time = min(results, key=lambda r: r["breakdown"].get("time_diff_minutes", 999))
    min_time["badges"].append("fastest")

    return results
