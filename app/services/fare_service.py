"""Fare calculation and CO2 savings service."""

# Average CO2 emissions per km for a solo car journey (grams)
CO2_PER_KM_CAR_SOLO = 170  # grams


def calculate_fare(ride_distance_km: float, price_per_km: float) -> float:
    """Calculate fare for a ride segment."""
    if ride_distance_km <= 0 or price_per_km <= 0:
        return 0.0
    return round(ride_distance_km * price_per_km, 2)


def co2_saved_grams(ride_distance_km: float, vehicle_type: str) -> float:
    """
    Estimate CO2 saved compared to a solo car journey.
    Assumes a two-wheeler emits ~40g/km and is pooled, saving the passenger trip.
    """
    if ride_distance_km <= 0:
        return 0.0
    vehicle_emissions = {"car": 60, "bike": 30, "scooter": 35}  # grams per km (shared)
    vehicle_co2 = vehicle_emissions.get(vehicle_type, 60)
    saved = (CO2_PER_KM_CAR_SOLO - vehicle_co2) * ride_distance_km
    return round(max(saved, 0), 1)


def format_fare(fare: float) -> str:
    """Format fare as currency string."""
    return f"₹{fare:.2f}"
