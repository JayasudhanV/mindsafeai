"""
location_distance_router.py
============================
Standalone FastAPI router for Location + Distance endpoints.

This router is COMPLETELY INDEPENDENT of the existing object-detection
routes and models. It only imports from location_distance.py.

Supports endpoints at both top-level and /sensor/ prefix:
- GET  /location  &  /sensor/location
- GET  /distance  &  /sensor/distance
- GET  /location-distance  &  /sensor/location-distance
- POST /location/update  &  /sensor/location/update
- POST /distance/update  &  /sensor/distance/update
- POST /gps-distance  &  /sensor/gps-distance

Integration (in main.py):
    from location_distance_router import router as location_distance_router
    app.include_router(location_distance_router)
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from location_distance import (
    LocationData,
    DistanceData,
    LocationDistanceStatus,
    calculate_gps_distance,
    get_location_distance_status,
    location_manager,
    distance_manager,
)

# ─────────────────────────────────────────────────────────────────────────────
# ROUTER
# ─────────────────────────────────────────────────────────────────────────────

router = APIRouter(
    tags=["Location & Distance"],
)


# ─────────────────────────────────────────────────────────────────────────────
# REQUEST BODIES
# ─────────────────────────────────────────────────────────────────────────────

class LocationUpdateRequest(BaseModel):
    """Body accepted by POST /location/update"""

    latitude:  Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-90.0 <= v <= 90.0):
            raise ValueError(f"latitude must be -90..90, got {v}")
        return v

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-180.0 <= v <= 180.0):
            raise ValueError(f"longitude must be -180..180, got {v}")
        return v


class DistanceUpdateRequest(BaseModel):
    """Body accepted by POST /distance/update"""

    distance_cm: float

    @field_validator("distance_cm")
    @classmethod
    def validate_distance(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v):
            raise ValueError("distance_cm must not be NaN or Infinity")
        if v < 0:
            raise ValueError(f"distance_cm must be non-negative, got {v}")
        return round(v, 4)


class GpsDistanceRequest(BaseModel):
    """Body accepted by POST /gps-distance"""

    lat1: float
    lon1: float
    lat2: float
    lon2: float


# ─────────────────────────────────────────────────────────────────────────────
# GET ENDPOINTS (Dual-path registered for maximum compatibility)
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/location",
    response_model=LocationData,
    summary="Get current GPS location",
)
@router.get(
    "/sensor/location",
    response_model=LocationData,
    include_in_schema=False,
)
def get_location() -> LocationData:
    """Return latest stored GPS location."""
    return location_manager.get_current_location()


@router.get(
    "/distance",
    response_model=DistanceData,
    summary="Get current ultrasonic distance",
)
@router.get(
    "/sensor/distance",
    response_model=DistanceData,
    include_in_schema=False,
)
def get_distance() -> DistanceData:
    """Return latest stored HC-SR04 distance measurement."""
    return distance_manager.get_current_distance()


@router.get(
    "/location-distance",
    response_model=LocationDistanceStatus,
    summary="Get combined location + distance status",
)
@router.get(
    "/sensor/location-distance",
    response_model=LocationDistanceStatus,
    include_in_schema=False,
)
def get_location_distance() -> LocationDistanceStatus:
    """Return combined snapshot of location and distance."""
    return get_location_distance_status()


# ─────────────────────────────────────────────────────────────────────────────
# POST ENDPOINTS (Dual-path registered for maximum compatibility)
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/location/update",
    response_model=LocationData,
    summary="Update GPS location",
)
@router.post(
    "/sensor/location/update",
    response_model=LocationData,
    include_in_schema=False,
)
def update_location(body: LocationUpdateRequest) -> LocationData:
    """Update GPS coordinates from ESP32 or HTTP client."""
    try:
        stored = location_manager.update_location(
            latitude=body.latitude,
            longitude=body.longitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return stored


@router.post(
    "/distance/update",
    response_model=DistanceData,
    summary="Update ultrasonic distance",
)
@router.post(
    "/sensor/distance/update",
    response_model=DistanceData,
    include_in_schema=False,
)
def update_distance(body: DistanceUpdateRequest) -> DistanceData:
    """Update HC-SR04 distance measurement in cm."""
    try:
        stored = distance_manager.update_distance(body.distance_cm)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return stored


@router.post(
    "/gps-distance",
    summary="Calculate Haversine distance between two GPS coordinates",
)
@router.post(
    "/sensor/gps-distance",
    include_in_schema=False,
)
def gps_distance(body: GpsDistanceRequest) -> dict:
    """Calculate geographical distance between two GPS points in metres."""
    distance_m = calculate_gps_distance(
        body.lat1, body.lon1,
        body.lat2, body.lon2,
    )
    return {
        "point_a": {"latitude": body.lat1, "longitude": body.lon1},
        "point_b": {"latitude": body.lat2, "longitude": body.lon2},
        "distance_m": round(distance_m, 2),
        "distance_km": round(distance_m / 1000.0, 4),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
