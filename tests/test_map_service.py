"""Unit tests for map_service.py"""
import math
import pytest
from app.services.map_service import (
    haversine, nearest_point_on_polyline, polyline_segment_distance,
    validate_pickup_drop, eta_along_route, direction_compatibility
)
from datetime import datetime


# Simple north-south polyline
POLY = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0], [4.0, 0.0]]


class TestHaversine:
    def test_same_point(self):
        assert haversine(12.9, 77.5, 12.9, 77.5) == 0.0

    def test_known_distance(self):
        # Roughly 111 km per degree latitude
        d = haversine(0, 0, 1, 0)
        assert 110 < d < 112

    def test_symmetric(self):
        d1 = haversine(12.9, 77.5, 13.0, 77.6)
        d2 = haversine(13.0, 77.6, 12.9, 77.5)
        assert abs(d1 - d2) < 1e-6


class TestNearestPoint:
    def test_on_line(self):
        lat, lng, idx, dist = nearest_point_on_polyline(POLY, 1.0, 0.0)
        assert idx == 1
        assert dist < 0.01

    def test_off_line(self):
        _, _, _, dist = nearest_point_on_polyline(POLY, 2.0, 1.0)
        # should be closest to [2.0, 0.0], about 111 km
        assert dist > 100

    def test_empty_polyline(self):
        lat, lng, idx, dist = nearest_point_on_polyline([], 5.0, 5.0)
        assert lat == 5.0 and lng == 5.0


class TestValidatePickupDrop:
    def test_valid(self):
        ok, msg = validate_pickup_drop(POLY, 1.0, 0.0, 3.0, 0.0)
        assert ok, msg

    def test_invalid_drop_before_pickup(self):
        ok, msg = validate_pickup_drop(POLY, 3.0, 0.0, 1.0, 0.0)
        assert not ok

    def test_empty_polyline(self):
        ok, msg = validate_pickup_drop([], 1.0, 0.0, 3.0, 0.0)
        assert not ok


class TestETAAlongRoute:
    def test_start_point(self):
        dep = datetime(2024, 1, 1, 8, 0)
        eta = eta_along_route(POLY, 0, dep)
        assert eta == dep

    def test_later_point(self):
        dep = datetime(2024, 1, 1, 8, 0)
        eta = eta_along_route(POLY, 2, dep, speed_kmh=111.0)  # ~1 degree = 111 km
        # 2 degrees at 111 km/h ~= 2 hours
        diff_minutes = (eta - dep).total_seconds() / 60
        assert 100 < diff_minutes < 130


class TestDirectionCompatibility:
    def test_same_direction(self):
        # Route goes north, passenger also goes north
        poly = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]
        penalty = direction_compatibility(poly, 0.0, 0.0, 2.0, 0.0)
        assert penalty < 0.1

    def test_opposite_direction(self):
        poly = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]
        penalty = direction_compatibility(poly, 2.0, 0.0, 0.0, 0.0)
        # going opposite = penalty close to 1
        assert penalty > 0.8
