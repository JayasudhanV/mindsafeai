"""
Safety Risk Engine Module
Combines Dumper Detections, Estimated Distances, and Weather Visibility Assessments to generate overall risk level.
"""

from typing import List, Dict, Any

class RiskEngine:
    def __init__(self):
        pass

    def evaluate_risk(self, detections: List[Dict[str, Any]], environment: Dict[str, Any]) -> Dict[str, Any]:
        """
        Risk Calculation Matrix:
        Evaluates dumper detection size, count, and ambient fog/visibility.
        Risk levels: LOW, MODERATE, HIGH, CRITICAL.
        """
        visibility_level = environment.get("visibility_level", "good")
        fog_score = environment.get("fog_score", 0.0)

        if not detections:
            if visibility_level == "critical":
                return {
                    "risk_level": "MODERATE",
                    "reason": "No dumpers currently detected, but dense fog/poor visibility requires caution.",
                    "recommended_action": "Reduce vehicle speed, maintain high beam fog lights."
                }
            return {
                "risk_level": "LOW",
                "reason": "No dumpers detected in camera field of view. Clear surrounding road.",
                "recommended_action": "Maintain standard open-cast haul road speed limit."
            }

        # Check maximum bounding box height to estimate proximity risk
        max_height = max(d.get("bounding_box", {}).get("pixel_height", 0) for d in detections)

        if max_height > 300 or (max_height > 180 and visibility_level in ["critical", "poor"]):
            risk_level = "CRITICAL"
            reason = f"CRITICAL COLLISION RISK: Large dumper in immediate vicinity under {visibility_level} visibility!"
            action = "IMMEDIATE ACTION REQUIRED: Apply brakes, sound warning horn, bring vehicle to complete stop."
        elif max_height > 150 or visibility_level in ["critical", "poor"]:
            risk_level = "HIGH"
            reason = f"HIGH RISK: Dumper detected ahead under {environment.get('visual_condition', 'foggy')} conditions."
            action = "SLOW DOWN: Reduce speed below 15 km/h, prepare to stop."
        elif max_height > 80 or fog_score > 0.45:
            risk_level = "MODERATE"
            reason = "MODERATE RISK: Dumper detected ahead on haul road."
            action = "PROCEED WITH CAUTION: Maintain safe follow distance."
        else:
            risk_level = "LOW"
            reason = "LOW RISK: Dumper detected at long range."
            action = "NORMAL OPERATION: Continue monitoring haul road."

        return {
            "risk_level": risk_level,
            "reason": reason,
            "recommended_action": action
        }
