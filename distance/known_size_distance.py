"""
Known Size Distance Estimator Module
Estimates dumper distance in meters using camera focal length, known physical dumper dimensions, and bounding box pixel measurements.
"""

from typing import Dict, Any
from config import config

class KnownSizeDistanceEstimator:
    def __init__(self, focal_length_px: float = config.CAMERA_CALIBRATION.focal_length_x,
                 real_width_m: float = config.DUMPER_DIMENSIONS.width_meters,
                 real_height_m: float = config.DUMPER_DIMENSIONS.height_meters):
        self.focal_length_px = focal_length_px
        self.real_width_m = real_width_m
        self.real_height_m = real_height_m

    def estimate_distance(self, bbox: Dict[str, int]) -> Dict[str, Any]:
        """
        Uses pin-hole camera formula: Distance = (Focal_Length * Real_Dimension) / Pixel_Dimension
        Accurately estimates distance in meters using aspect-ratio weighting.
        """
        pixel_width = max(bbox["width"], 1)
        pixel_height = max(bbox["height"], 1)

        # Pin-hole camera optics distance calculation
        distance_by_width = (self.focal_length_px * self.real_width_m) / pixel_width
        distance_by_height = (self.focal_length_px * self.real_height_m) / pixel_height

        # Calculate aspect ratio consistency check
        aspect_ratio = pixel_width / float(pixel_height)
        expected_aspect = self.real_width_m / self.real_height_m

        # If bounding box is un-cropped, weight height calculation more heavily (height is less affected by dumper turning angle)
        if 0.7 * expected_aspect <= aspect_ratio <= 1.3 * expected_aspect:
            estimated_distance_m = 0.6 * distance_by_height + 0.4 * distance_by_width
            confidence = "high"
        else:
            # Partial bounding box / side angle view
            estimated_distance_m = distance_by_height
            confidence = "medium"

        category = self.categorize_distance(estimated_distance_m)

        return {
            "estimated_distance_meters": round(estimated_distance_m, 2),
            "distance_by_width_meters": round(distance_by_width, 2),
            "distance_by_height_meters": round(distance_by_height, 2),
            "distance_confidence": confidence,
            "distance_method": "calibrated_camera_known_dimensions",
            "category": category
        }

    @staticmethod
    def categorize_distance(distance_m: float) -> str:
        thresh = config.DISTANCE_THRESHOLDS
        if distance_m <= thresh.critical_max:
            return "critical"
        elif distance_m <= thresh.very_near_max:
            return "very_near"
        elif distance_m <= thresh.near_max:
            return "near"
        elif distance_m <= thresh.medium_max:
            return "medium"
        else:
            return "far"
