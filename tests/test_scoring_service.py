"""Unit tests for scoring_service.py"""
import json
import pytest
from datetime import datetime
from unittest.mock import MagicMock
from app.services.scoring_service import score_route, assign_badges

POLY = [[12.93, 77.62], [12.94, 77.61], [12.95, 77.60],
        [12.96, 77.59], [12.97, 77.58], [12.98, 77.57]]

WEIGHTS = {
    "pickup_walk": 2.0, "drop_walk": 1.5, "time_diff": 0.5,
    "fare": 0.1, "vehicle_penalty": 5.0, "overlap_penalty": 3.0,
}


def make_mock_route(vehicle="car", price_per_km=5.0, seats=2, departure=None):
    route = MagicMock()
    route.get_polyline.return_value = POLY
    route.vehicle_type = vehicle
    route.price_per_km = price_per_km
    route.seats_available = seats
    route.departure_datetime = departure or datetime(2024, 1, 1, 9, 0)
    return route


class TestScoreRoute:
    def test_returns_tuple(self):
        route = make_mock_route()
        score, breakdown = score_route(
            route, 12.93, 77.625, 12.97, 77.585,
            datetime(2024, 1, 1, 9, 0), "car", WEIGHTS
        )
        assert isinstance(score, float)
        assert isinstance(breakdown, dict)

    def test_vehicle_mismatch_penalty(self):
        route = make_mock_route(vehicle="car")
        s_match, _ = score_route(route, 12.93, 77.625, 12.97, 77.585,
                                 datetime(2024, 1, 1, 9, 0), "car", WEIGHTS)
        s_mismatch, _ = score_route(route, 12.93, 77.625, 12.97, 77.585,
                                    datetime(2024, 1, 1, 9, 0), "bike", WEIGHTS)
        assert s_mismatch > s_match

    def test_full_seats_penalty(self):
        route_full = make_mock_route(seats=0)
        route_ok = make_mock_route(seats=2)
        s_full, _ = score_route(route_full, 12.93, 77.625, 12.97, 77.585,
                                datetime(2024, 1, 1, 9, 0), "car", WEIGHTS)
        s_ok, _ = score_route(route_ok, 12.93, 77.625, 12.97, 77.585,
                               datetime(2024, 1, 1, 9, 0), "car", WEIGHTS)
        assert s_full > s_ok + 50  # seat penalty = 100

    def test_reverse_direction_high_score(self):
        route = make_mock_route()
        # Passenger going opposite direction
        score, breakdown = score_route(
            route, 12.97, 77.585, 12.93, 77.625,
            datetime(2024, 1, 1, 9, 0), "car", WEIGHTS
        )
        assert score > 900  # reverse direction gets max penalty


class TestAssignBadges:
    def test_best_route_badge(self):
        route_a = make_mock_route()
        route_b = make_mock_route()
        scored = [(route_a, 5.0, {"walk_to_pickup_km": 0.2, "walk_from_drop_km": 0.1,
                                   "fare_estimate": 20, "time_diff_minutes": 5, "vehicle_match": True}),
                  (route_b, 10.0, {"walk_to_pickup_km": 0.5, "walk_from_drop_km": 0.3,
                                    "fare_estimate": 30, "time_diff_minutes": 10, "vehicle_match": False})]
        results = assign_badges(scored)
        assert 'best_route' in results[0]['badges']
        assert 'best_route' not in results[1]['badges']

    def test_cheapest_badge(self):
        route_a = make_mock_route()
        route_b = make_mock_route()
        scored = [(route_a, 5.0, {"walk_to_pickup_km": 0.5, "walk_from_drop_km": 0.5,
                                   "fare_estimate": 10, "time_diff_minutes": 5, "vehicle_match": True}),
                  (route_b, 8.0, {"walk_to_pickup_km": 0.3, "walk_from_drop_km": 0.3,
                                   "fare_estimate": 30, "time_diff_minutes": 5, "vehicle_match": True})]
        results = assign_badges(scored)
        cheapest = next(r for r in results if 'cheapest' in r['badges'])
        assert cheapest['breakdown']['fare_estimate'] == 10

    def test_empty(self):
        assert assign_badges([]) == []
