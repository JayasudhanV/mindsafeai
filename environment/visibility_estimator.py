"""
Visibility Estimator & Image Quality Analysis Module
Combines fog metrics, AI weather classification, and long-range object attenuation to output visibility level.
"""

from typing import Dict, List, Any

class VisibilityEstimator:
    def __init__(self):
        pass

    def evaluate_visibility(self, fog_metrics: Dict[str, Any], weather_info: Dict[str, Any], detections: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates overall visual visibility status and confidence.
        Uses distant dumper detection dropoff heuristic as long-range visibility verification.
        """
        fog_score = fog_metrics.get("fog_score", 0.0)
        condition = weather_info.get("visual_weather_condition", "clear")
        
        # Check long range detection dropoff
        has_distant_detections = any(d.get("distance", {}).get("estimated_meters", 0) > 60 for d in detections)
        has_near_detections = any(d.get("distance", {}).get("estimated_meters", 100) < 30 for d in detections)

        if fog_score >= 0.70 or condition == "dense_fog":
            visibility_level = "critical"
            estimated_visibility_status = "very_low"
            range_estimate_m = "< 20m"
        elif fog_score >= 0.45 or condition in ["moderate_fog", "dust_haze"]:
            visibility_level = "poor"
            estimated_visibility_status = "low"
            range_estimate_m = "20m - 50m"
        elif fog_score >= 0.25 or condition == "light_fog":
            visibility_level = "moderate"
            estimated_visibility_status = "medium"
            range_estimate_m = "50m - 100m"
        else:
            visibility_level = "good"
            estimated_visibility_status = "high"
            range_estimate_m = "> 100m"

        # If near dumpers detected but zero distant dumpers amidst low fog metrics, adjust attenuation warning
        long_range_attenuation = False
        if has_near_detections and not has_distant_detections and fog_score > 0.4:
            long_range_attenuation = True

        combined_confidence = round((weather_info.get("confidence", 0.8) + (1.0 - abs(fog_score - 0.5))) / 2.0, 2)
        combined_confidence = min(0.98, max(0.60, combined_confidence))

        return {
            "visual_condition": condition,
            "weather_confidence": weather_info.get("confidence", 0.85),
            "visibility_level": visibility_level,
            "estimated_visibility_status": estimated_visibility_status,
            "estimated_sight_range": range_estimate_m,
            "fog_score": fog_score,
            "long_range_attenuation_warning": long_range_attenuation,
            "overall_visibility_confidence": combined_confidence
        }
