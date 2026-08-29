"""
MineSafe AI Configuration File
Central settings for Dumper Detection, Distance Estimation, Weather & Visibility Analysis, and Safety Risk Engine.
"""

import os
from pydantic import BaseModel, Field

class CameraCalibrationConfig(BaseModel):
    # Default focal length in pixels (typical HD camera ~800-1200px focal length for standard FOV)
    focal_length_x: float = 1000.0
    focal_length_y: float = 1000.0
    principal_point_x: float = 640.0
    principal_point_y: float = 360.0
    distortion_coeffs: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    image_width: int = 1280
    image_height: int = 720

class DumperDimensionsConfig(BaseModel):
    # Physical dimensions of typical mining dumpers/haul trucks (e.g. Caterpillar 777 / Komatsu HD785)
    width_meters: float = 6.5   # Average width across dump body / mirrors
    height_meters: float = 5.2  # Height to canopy / dump bed edge
    length_meters: float = 10.5 # Length front to rear bumper

class DistanceCategoryThresholds(BaseModel):
    critical_max: float = 10.0      # < 10m -> CRITICAL
    very_near_max: float = 20.0     # 10m - 20m -> VERY NEAR
    near_max: float = 50.0          # 20m - 50m -> NEAR
    medium_max: float = 100.0       # 50m - 100m -> MEDIUM
    # > 100m -> FAR

class Config:
    PROJECT_NAME: str = "MineSafe AI Backend"
    VERSION: str = "1.0.0"
    
    # Camera Source: 1 for external USB webcam, 0 for laptop integrated camera
    DEFAULT_CAMERA_INDEX: int = int(os.getenv("CAMERA_INDEX", "1"))

    # AI Model
    YOLO_MODEL_PATH: str = os.getenv("YOLO_MODEL_PATH", "yolov8n.pt")
    YOLO_CONF_THRESHOLD: float = 0.35
    DUMPER_CLASS_ID: int = 0
    DUMPER_CLASS_NAME: str = "dumper"
    
    # Distance Estimation
    CAMERA_CALIBRATION: CameraCalibrationConfig = CameraCalibrationConfig()
    DUMPER_DIMENSIONS: DumperDimensionsConfig = DumperDimensionsConfig()
    DISTANCE_THRESHOLDS: DistanceCategoryThresholds = DistanceCategoryThresholds()
    SMOOTHING_WINDOW_SIZE: int = 5  # Frames to average for distance stabilization
    
    # In-memory Ring Buffer limit
    MAX_EVENT_HISTORY: int = 200

config = Config()
