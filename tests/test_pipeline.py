"""
End-to-End Test Suite for MineSafe AI Backend System
Verifies pipeline execution across all three camera-based AI features:
1. Dumper Detection
2. Distance Estimation & Temporal Smoothing
3. Weather / Fog Visibility Analysis
4. Safety Risk Engine
"""

import cv2
import numpy as np
from fastapi.testclient import TestClient
from main import app
from api.routes import process_frame_pipeline

client = TestClient(app)

def create_synthetic_mining_frame(fog_level: float = 0.0) -> np.ndarray:
    """Generates synthetic RGB camera frame with a dumper object bounding region and customizable fog."""
    width, height = 1280, 720
    frame = np.ones((height, width, 3), dtype=np.uint8) * 120 # Open-cast mine ground gray/brown
    
    # Draw simulated dumper truck (red/yellow box in center ground)
    cv2.rectangle(frame, (400, 300), (880, 660), (30, 160, 240), -1) # Yellow dump body
    cv2.rectangle(frame, (450, 480), (830, 660), (40, 40, 40), -1)   # Tires & chassis

    # Add synthetic fog overlay if requested
    if fog_level > 0.0:
        white_fog = np.ones((height, width, 3), dtype=np.uint8) * 230
        frame = cv2.addWeighted(frame, 1.0 - fog_level, white_fog, fog_level, 0)

    return frame

def test_pipeline_synthetic_clear():
    frame = create_synthetic_mining_frame(fog_level=0.1)
    res = process_frame_pipeline(frame)

    assert "timestamp" in res
    assert "detections" in res
    assert "environment" in res
    assert "safety_assessment" in res
    assert res["environment"]["visual_condition"] in ["clear", "light_fog"]
    print("Clear Frame Pipeline Test PASSED ✅")

def test_pipeline_synthetic_fog():
    frame = create_synthetic_mining_frame(fog_level=0.75)
    res = process_frame_pipeline(frame)

    assert res["environment"]["visibility_level"] in ["critical", "poor"]
    assert res["environment"]["fog_score"] > 0.4
    print("Dense Fog Pipeline Test PASSED ✅")

def test_api_endpoints():
    # Test /health
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "healthy"

    # Test /model/status
    r_model = client.get("/model/status")
    assert r_model.status_code == 200
    assert r_model.json()["camera_only_architecture"] is True

    # Test /detect/image with encoded synthetic image
    frame = create_synthetic_mining_frame(fog_level=0.2)
    _, img_encoded = cv2.imencode('.jpg', frame)
    files = {"file": ("test.jpg", img_encoded.tobytes(), "image/jpeg")}
    
    r_detect = client.post("/detect/image", files=files)
    assert r_detect.status_code == 200
    json_data = r_detect.json()
    assert "detections" in json_data
    assert "environment" in json_data
    assert "safety_assessment" in json_data

    # Test /detections/latest
    r_latest = client.get("/detections/latest")
    assert r_latest.status_code == 200

    # Test /events
    r_events = client.get("/events")
    assert r_events.status_code == 200

    print("All FastAPI Endpoint Integration Tests PASSED ✅")

if __name__ == "__main__":
    test_pipeline_synthetic_clear()
    test_pipeline_synthetic_fog()
    test_api_endpoints()
