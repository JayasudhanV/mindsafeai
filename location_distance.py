"""
location_distance.py
====================
Completely independent Location + Distance module for MineSafe AI.

This module is ISOLATED from the existing object-detection code.
It handles:
  - GPS location (latitude, longitude, timestamp)
  - HC-SR04 ultrasonic distance (distance_cm, distance_m, status, timestamp)
  - Thread-safe shared state
  - Distance classification
  - Haversine GPS-to-GPS distance calculation
  - Dual UDP (port 5000) + HTTP receiver support for maximum hardware compatibility

NO existing FastAPI detection code is modified or imported here.
"""

from __future__ import annotations

import math
import socket
import threading
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, field_validator


# ─────────────────────────────────────────────────────────────────────────────
# DISTANCE CLASSIFICATION THRESHOLDS  (configurable constants)
# ─────────────────────────────────────────────────────────────────────────────

DISTANCE_VERY_CLOSE_CM: float = 50.0    # < 50 cm
DISTANCE_CLOSE_CM: float      = 100.0   # 50 – 100 cm
DISTANCE_MEDIUM_CM: float     = 200.0   # 100 – 200 cm
DISTANCE_FAR_CM: float        = 500.0   # 200 – 500 cm
# > 500 cm  → VERY_FAR


# ─────────────────────────────────────────────────────────────────────────────
# PYDANTIC MODELS
# ─────────────────────────────────────────────────────────────────────────────

class LocationData(BaseModel):
    """Represents a GPS location from the ESP32."""

    latitude:  Optional[float] = None
    longitude: Optional[float] = None
    timestamp: datetime        = None  # type: ignore[assignment]

    def model_post_init(self, __context) -> None:
        if self.timestamp is None:
            object.__setattr__(self, "timestamp", datetime.now(timezone.utc))

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-90.0 <= v <= 90.0):
            raise ValueError(f"Latitude must be between -90 and 90, got {v}")
        return v

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-180.0 <= v <= 180.0):
            raise ValueError(f"Longitude must be between -180 and 180, got {v}")
        return v


class DistanceData(BaseModel):
    """Represents an HC-SR04 ultrasonic distance measurement."""

    distance_cm: float        = 0.0
    distance_m:  float        = 0.0
    status:      str          = "UNKNOWN"
    timestamp:   datetime     = None  # type: ignore[assignment]

    def model_post_init(self, __context) -> None:
        if self.timestamp is None:
            object.__setattr__(self, "timestamp", datetime.now(timezone.utc))
        object.__setattr__(self, "distance_m", round(self.distance_cm / 100.0, 4))
        object.__setattr__(self, "status", classify_distance(self.distance_cm))

    @field_validator("distance_cm")
    @classmethod
    def validate_distance(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v):
            raise ValueError("distance_cm must not be NaN or Infinity")
        if v < 0:
            raise ValueError(f"distance_cm must be non-negative, got {v}")
        return round(v, 4)


class LocationDistanceStatus(BaseModel):
    """Combined snapshot of current location + distance."""

    location:  LocationData
    distance:  DistanceData
    timestamp: datetime = None  # type: ignore[assignment]

    def model_post_init(self, __context) -> None:
        if self.timestamp is None:
            object.__setattr__(self, "timestamp", datetime.now(timezone.utc))


# ─────────────────────────────────────────────────────────────────────────────
# DISTANCE CLASSIFICATION
# ─────────────────────────────────────────────────────────────────────────────

def classify_distance(distance_cm: float) -> str:
    """
    Return a human-readable classification based on configurable thresholds.
    """
    if distance_cm <= 0.0:
        return "NO_OBJECT"
    elif distance_cm < DISTANCE_VERY_CLOSE_CM:
        return "VERY_CLOSE"
    elif distance_cm < DISTANCE_CLOSE_CM:
        return "CLOSE"
    elif distance_cm < DISTANCE_MEDIUM_CM:
        return "MEDIUM"
    elif distance_cm < DISTANCE_FAR_CM:
        return "FAR"
    else:
        return "VERY_FAR"


# ─────────────────────────────────────────────────────────────────────────────
# HAVERSINE GPS DISTANCE
# ─────────────────────────────────────────────────────────────────────────────

_EARTH_RADIUS_M: float = 6_371_000.0  # metres


def calculate_gps_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the great-circle distance between two GPS coordinates
    using the Haversine formula. Returns distance in metres.
    """
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return _EARTH_RADIUS_M * c


# ─────────────────────────────────────────────────────────────────────────────
# LOCATION MANAGER  (thread-safe)
# ─────────────────────────────────────────────────────────────────────────────

class LocationManager:
    """Thread-safe store for the latest GPS location."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest: LocationData = LocationData(
            latitude=None,
            longitude=None,
        )

    def update_location(
        self,
        latitude:  Optional[float],
        longitude: Optional[float],
    ) -> LocationData:
        new_loc = LocationData(
            latitude=latitude,
            longitude=longitude,
            timestamp=datetime.now(timezone.utc),
        )
        with self._lock:
            self._latest = new_loc
        return new_loc

    def get_current_location(self) -> LocationData:
        with self._lock:
            return self._latest


# ─────────────────────────────────────────────────────────────────────────────
# DISTANCE MANAGER  (thread-safe)
# ─────────────────────────────────────────────────────────────────────────────

class DistanceManager:
    """Thread-safe store for the latest HC-SR04 ultrasonic measurement."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest: DistanceData = DistanceData(
            distance_cm=0.0,
            distance_m=0.0,
            status="NO_OBJECT",
        )

    def update_distance(self, distance_cm: float) -> DistanceData:
        new_dist = DistanceData(
            distance_cm=distance_cm,
            timestamp=datetime.now(timezone.utc),
        )
        with self._lock:
            self._latest = new_dist
        return new_dist

    def get_current_distance(self) -> DistanceData:
        with self._lock:
            return self._latest


# ─────────────────────────────────────────────────────────────────────────────
# MODULE-LEVEL SINGLETONS
# ─────────────────────────────────────────────────────────────────────────────

location_manager = LocationManager()
distance_manager = DistanceManager()


def get_location_distance_status() -> LocationDistanceStatus:
    return LocationDistanceStatus(
        location=location_manager.get_current_location(),
        distance=distance_manager.get_current_distance(),
        timestamp=datetime.now(timezone.utc),
    )


# ─────────────────────────────────────────────────────────────────────────────
# UDP LISTENER FOR ESP32 BROADCAST (Port 5000)
# ─────────────────────────────────────────────────────────────────────────────

_udp_listener_started = False
_udp_listener_lock = threading.Lock()


def start_udp_listener(port: int = 5000) -> None:
    """
    Background UDP listener thread that listens for ESP32 broadcasts
    in format: ESP32,latitude,longitude,speed,distance
    """
    global _udp_listener_started
    with _udp_listener_lock:
        if _udp_listener_started:
            return
        _udp_listener_started = True

    def _listen() -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
        except Exception:
            return

        while True:
            try:
                data, _ = sock.recvfrom(1024)
                text = data.decode("utf-8", errors="ignore").strip()
                if text.startswith("ESP32,"):
                    parts = text.split(",")
                    if len(parts) >= 5:
                        lat = float(parts[1])
                        lon = float(parts[2])
                        dist = float(parts[4])

                        has_gps = (lat != 0.0 and lon != 0.0)
                        location_manager.update_location(
                            latitude=lat if has_gps else None,
                            longitude=lon if has_gps else None,
                        )
                        if dist >= 0:
                            distance_manager.update_distance(dist)
            except Exception:
                pass

    t = threading.Thread(target=_listen, daemon=True)
    t.start()


# Auto-start UDP listener on import
start_udp_listener(5000)
