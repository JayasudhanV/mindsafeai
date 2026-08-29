"""
Distance Estimator Module
Monocular camera-based distance estimation using YOLO bounding box width, camera focal length, and known dumper physical width.
Formula:
Distance (meters) = (Real Object Width in meters * Camera Focal Length in pixels) / Detected Object Width in pixels
"""

import os
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False
import logging
import numpy as np
from typing import Dict, Any, Optional

# Configure detailed logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DistanceEstimator")

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config", "dumper_config.yaml")
CALIBRATION_NPZ_PATH = os.path.join(os.path.dirname(__file__), "..", "calibration", "camera_calibration.npz")

class DistanceEstimator:
    def __init__(self, config_path: str = CONFIG_PATH, calibration_path: str = CALIBRATION_NPZ_PATH):
        self.config_path = config_path
        self.calibration_path = calibration_path
        self.known_width_cm: float = 700.0  # Default 700 cm (7.0 meters)
        self.focal_length_pixels: float = 1200.0
        self.calibration_method: str = "fallback_monocular_camera"
        self.calibration_available: bool = False

        self._load_config()
        self._load_calibration()

    def _load_config(self):
        """Loads known_width_cm from dumper_config.yaml."""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, "r") as f:
                    cfg = yaml.safe_load(f)
                    if cfg and "dumper" in cfg:
                        if "known_width_cm" in cfg["dumper"]:
                            self.known_width_cm = float(cfg["dumper"]["known_width_cm"])
                        elif "known_width_meters" in cfg["dumper"]:
                            self.known_width_cm = float(cfg["dumper"]["known_width_meters"]) * 100.0
                    if cfg and "distance" in cfg:
                        self.focal_length_pixels = float(cfg["distance"].get("focal_length_pixels", 1200.0))
                logger.info(f"Loaded config: Known Dumper Width = {self.known_width_cm} cm")
            else:
                logger.warning(f"Config file {self.config_path} not found. Using default dumper width = {self.known_width_cm} cm")
        except Exception as e:
            logger.error(f"Error loading dumper config: {e}")

    def _load_calibration(self):
        """Loads camera focal length from camera_calibration.npz or uses fallback calibration."""
        try:
            if os.path.exists(self.calibration_path):
                data = np.load(self.calibration_path)
                if "focal_length_pixels" in data:
                    self.focal_length_pixels = float(data["focal_length_pixels"])
                elif "camera_matrix" in data:
                    mtx = data["camera_matrix"]
                    self.focal_length_pixels = float(mtx[0, 0])
                self.calibration_method = "calibrated_monocular_camera"
                self.calibration_available = True
                logger.info(f"Loaded NPZ calibration: Focal Length = {self.focal_length_pixels} pixels")
            else:
                # Calculate fallback focal length: Focal Length = (Detected Width * Known Distance in cm) / Real Width in cm
                fallback_dist_cm = 2000.0  # 20 meters = 2000 cm
                fallback_real_w_cm = self.known_width_cm
                fallback_pixel_w = 420.0
                self.focal_length_pixels = (fallback_pixel_w * fallback_dist_cm) / fallback_real_w_cm
                self.calibration_method = "monocular_camera_known_width"
                self.calibration_available = False
                logger.info(f"Calibration file NPZ not found. Computed fallback Focal Length = {self.focal_length_pixels} pixels")
        except Exception as e:
            logger.error(f"Error loading calibration NPZ file: {e}")

    def calculate_focal_length_fallback(self, known_distance_cm: float, real_width_cm: float, pixel_width: float) -> float:
        """
        Calculates and stores fallback focal length in pixels:
        Focal Length = (Pixel Width * Known Distance in cm) / Real Object Width in cm
        """
        if real_width_cm <= 0 or pixel_width <= 0:
            logger.error("ERROR: Real object width and pixel width must be > 0")
            raise ValueError("Invalid parameters for focal length calculation")

        focal_length = (pixel_width * known_distance_cm) / real_width_cm
        self.focal_length_pixels = focal_length
        self.calibration_method = "calibrated_focal_length_cm"
        logger.info(f"Saved fallback Focal Length: {focal_length:.2f} pixels (from distance {known_distance_cm} cm, width {real_width_cm} cm, {pixel_width} px)")
        
        # Save to npz file
        os.makedirs(os.path.dirname(self.calibration_path), exist_ok=True)
        np.savez(self.calibration_path, focal_length_pixels=focal_length)
        return focal_length

    def estimate_distance(self, pixel_width: float, detection_confidence: float = 1.0) -> Dict[str, Any]:
        """
        Calculates estimated distance in centimeters:
        Distance (cm) = (Real Object Width in cm * Camera Focal Length in px) / Detected Bounding Box Width in px
        """
        if pixel_width <= 0:
            logger.error("ERROR: Bounding box pixel width is zero!")
            return {
                "distance_cm": None,
                "confidence": "LOW",
                "method": self.calibration_method,
                "error": "Bounding box width is zero"
            }

        if self.known_width_cm <= 0:
            logger.error("ERROR: Dumper width in cm not configured!")
            return {
                "distance_cm": None,
                "confidence": "LOW",
                "method": self.calibration_method,
                "error": "Dumper width not configured"
            }

        if self.focal_length_pixels <= 0:
            logger.error("ERROR: Focal length unavailable!")
            return {
                "distance_cm": None,
                "confidence": "LOW",
                "method": self.calibration_method,
                "error": "Focal length unavailable"
            }

        # Main Distance Formula in Centimeters (cm)
        distance_cm = (self.known_width_cm * self.focal_length_pixels) / float(pixel_width)

        # Distance Confidence Evaluation
        if self.calibration_available and detection_confidence >= 0.85 and pixel_width > 50:
            confidence = "HIGH"
        elif detection_confidence >= 0.50 and pixel_width > 20:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        logger.info("================ DUMPER DISTANCE ESTIMATION (CM) ================")
        logger.info(f"Detected Object Bounding Box Width : {pixel_width} pixels")
        logger.info(f"Known Dumper Physical Width        : {self.known_width_cm} cm")
        logger.info(f"Camera Optical Focal Length        : {self.focal_length_pixels:.1f} pixels")
        logger.info(f"Calculated Estimated Distance      : {distance_cm:.1f} cm ({distance_cm/100.0:.2f} m)")
        logger.info(f"Distance Estimation Confidence     : {confidence}")
        logger.info("================================================================")

        return {
            "distance_cm": round(distance_cm, 1),
            "distance_meters": round(distance_cm / 100.0, 2),
            "confidence": confidence,
            "method": self.calibration_method
        }
