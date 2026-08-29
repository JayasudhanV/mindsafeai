"""
Fog Detector Module
Analyzes contrast reduction, edge sharpness (Laplacian variance), color saturation drops, and Dark Channel Prior (DCP) transmission to quantify fog/haze score.
"""

import cv2
import numpy as np
from typing import Dict, Any

class FogDetector:
    def __init__(self):
        pass

    def compute_dark_channel(self, image: np.ndarray, patch_size: int = 15) -> np.ndarray:
        """Computes Dark Channel Prior map."""
        min_channel = np.min(image, axis=2)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (patch_size, patch_size))
        dark_channel = cv2.erode(min_channel, kernel)
        return dark_channel

    def analyze(self, frame: np.ndarray) -> Dict[str, Any]:
        """
        Calculates image quality metrics to estimate fog score (0.0 clear to 1.0 extreme fog).
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 1. Edge Sharpness (Laplacian variance) - Fog reduces edge sharpness drastically
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        # Standard clear day Laplacian var is usually > 300, heavy fog < 50
        sharpness_score = min(1.0, max(0.0, laplacian_var / 400.0))

        # 2. RMS Contrast - Fog flattens image contrast
        contrast = float(gray.std())
        contrast_score = min(1.0, max(0.0, contrast / 70.0))

        # 3. Dark Channel Mean - Heavy fog increases atmospheric light in dark channel
        dark_channel = self.compute_dark_channel(frame)
        dark_channel_mean = float(np.mean(dark_channel))
        dcp_fog_indicator = min(1.0, max(0.0, dark_channel_mean / 220.0))

        # 4. Color Saturation Drop (HSV space)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        saturation_mean = float(np.mean(hsv[:, :, 1]))
        saturation_score = min(1.0, max(0.0, saturation_mean / 120.0))

        # Combined Fog Score (0.0 clear -> 1.0 dense fog)
        fog_score = (
            (1.0 - sharpness_score) * 0.35 +
            (1.0 - contrast_score) * 0.25 +
            dcp_fog_indicator * 0.25 +
            (1.0 - saturation_score) * 0.15
        )
        fog_score = round(min(1.0, max(0.0, fog_score)), 4)

        return {
            "fog_score": fog_score,
            "edge_sharpness_var": round(laplacian_var, 2),
            "rms_contrast": round(contrast, 2),
            "dark_channel_intensity": round(dark_channel_mean, 2),
            "saturation_level": round(saturation_mean, 2)
        }
