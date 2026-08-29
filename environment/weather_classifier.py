"""
AI Weather Classifier Module
Combines computer vision metrics with AI heuristic feature extraction to classify visual weather conditions:
clear, light_fog, moderate_fog, dense_fog, rain, dust_haze, low_light.
"""

import cv2
import numpy as np
from typing import Dict, Any

class WeatherClassifier:
    def __init__(self):
        self.weather_classes = [
            "clear", "light_fog", "moderate_fog", "dense_fog", "rain", "dust_haze", "low_light"
        ]

    def classify(self, frame: np.ndarray, fog_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Classifies visual weather condition based on brightness, fog score, and contrast.
        """
        fog_score = fog_metrics.get("fog_score", 0.0)
        contrast = fog_metrics.get("rms_contrast", 50.0)
        
        # Calculate mean brightness
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))

        # Check for low light condition
        if mean_brightness < 40.0:
            condition = "low_light"
            confidence = min(0.95, round(1.0 - (mean_brightness / 40.0), 2))
        # Dust / Haze check: Yellow/Brown tint + moderate fog score
        elif fog_score > 0.4 and self._is_dust_tint(frame):
            condition = "dust_haze"
            confidence = round(0.85 + (fog_score * 0.1), 2)
        # Fog classification based on fog_score thresholds
        elif fog_score >= 0.70:
            condition = "dense_fog"
            confidence = round(min(0.98, 0.75 + fog_score * 0.2), 2)
        elif fog_score >= 0.45:
            condition = "moderate_fog"
            confidence = round(min(0.95, 0.70 + fog_score * 0.2), 2)
        elif fog_score >= 0.25:
            condition = "light_fog"
            confidence = round(min(0.90, 0.65 + fog_score * 0.2), 2)
        else:
            condition = "clear"
            confidence = round(min(0.99, 1.0 - fog_score), 2)

        return {
            "visual_weather_condition": condition,
            "confidence": confidence,
            "mean_brightness": round(mean_brightness, 2)
        }

    def _is_dust_tint(self, frame: np.ndarray) -> bool:
        """Determines if image has yellow-red open-cast mine dust tint."""
        b, g, r = cv2.split(frame)
        r_mean = float(np.mean(r))
        b_mean = float(np.mean(b))
        # Open-cast iron ore mine dust typically shifts ratio R > B significantly
        return (r_mean - b_mean) > 30.0
