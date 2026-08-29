"""
FastAPI Routes for MineSafe AI Backend
Provides REST endpoints:
- GET  /health
- GET  /model/status
- POST /detect/image
- POST /detect/video
- GET  /detections/latest
- GET  /detections/history
- GET  /environment/current
- GET  /system/status
- GET  /events
- POST /sync
"""

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
import cv2
import numpy as np
from collections import deque
from typing import List, Dict, Any

from camera.camera_capture import CameraCapture
from ai.yolo_detector import YOLODumperDetector
from ai.object_tracker import SimpleCentroidTracker
from environment.weather_classifier import WeatherClassifier
from environment.fog_detector import FogDetector
from environment.visibility_estimator import VisibilityEstimator
from safety.risk_engine import RiskEngine
from config import config

router = APIRouter()

# Initialize Core AI pipeline components in memory
yolo_detector = YOLODumperDetector()
tracker = SimpleCentroidTracker()
fog_detector = FogDetector()
weather_classifier = WeatherClassifier()
visibility_estimator = VisibilityEstimator()
risk_engine = RiskEngine()

# In-memory Event Ring Buffer
event_history: deque = deque(maxlen=config.MAX_EVENT_HISTORY)
latest_frame_result: Dict[str, Any] = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "detections": [],
    "environment": {
        "visual_condition": "clear",
        "weather_confidence": 0.95,
        "visibility_level": "good"
    },
    "safety_assessment": {
        "risk_level": "LOW",
        "reason": "System initialized. No frame processed yet."
    }
}

# Live Camera Stream Producer
active_camera_capture: CameraCapture = CameraCapture(config.DEFAULT_CAMERA_INDEX)

def draw_annotations(frame: np.ndarray, result: Dict[str, Any]) -> np.ndarray:
    """Draws dumper bounding boxes, fog scores, and risk banner on camera frame."""
    annotated = frame.copy()
    
    # 1. Draw Dumper Detections
    for det in result.get("detections", []):
        bbox = det["bounding_box"]
        track_id = det.get("track_id", 0)
        conf = det.get("confidence", 0.0)

        color = (0, 255, 0) # Green box for detected dumper

        x1, y1, x2, y2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 3)

        # Prominent label displaying Dumper ID & Confidence
        label_text = f"DUMPER #{track_id} ({int(conf*100)}%)"

        # Background text filled rectangle for maximum readability
        cv2.rectangle(annotated, (x1, max(y1 - 35, 0)), (x1 + 260, max(y1, 35)), (0, 0, 0), -1)
        cv2.putText(annotated, label_text, (x1 + 5, max(y1 - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    # 2. Draw Safety Risk & Visibility Telemetry Banner
    env = result.get("environment", {})
    safety = result.get("safety_assessment", {})
    risk = safety.get("risk_level", "LOW")
    weather = env.get("visual_condition", "clear").upper()
    vis_level = env.get("visibility_level", "good").upper()

    banner_color = (0, 180, 0) # Green
    if risk == "CRITICAL":
        banner_color = (0, 0, 220) # Red
    elif risk == "HIGH":
        banner_color = (0, 140, 255) # Orange

    cv2.rectangle(annotated, (0, 0), (annotated.shape[1], 45), (20, 20, 20), -1)
    cv2.putText(annotated, f"RISK: {risk}", (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, banner_color, 2)
    cv2.putText(annotated, f"WEATHER: {weather} | VISIBILITY: {vis_level}", (250, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

    return annotated

def generate_live_mjpeg_stream(camera_index: int = config.DEFAULT_CAMERA_INDEX):
    """Generator function yielding multipart JPEG stream for real-time browser video."""
    cam = CameraCapture(camera_index)
    if not cam.open():
        # Try fallback camera index if primary USB camera index fails to open
        cam = CameraCapture(0 if camera_index != 0 else 1)
        if not cam.open():
            blank = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(blank, "WEBCAM NOT FOUND / IN USE", (50, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            _, jpeg = cv2.imencode('.jpg', blank)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
            return

    try:
        while True:
            frame = cam.read_frame()
            if frame is None:
                break
            
            # Process AI pipeline on live camera frame
            result = process_frame_pipeline(frame, camera_id="LIVE_WEBCAM_01")
            
            # Draw telemetry & bounding boxes
            annotated_frame = draw_annotations(frame, result)
            
            _, jpeg = cv2.imencode('.jpg', annotated_frame)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
    finally:
        cam.release()

def process_frame_pipeline(frame: np.ndarray, camera_id: str = "CAM_01") -> Dict[str, Any]:
    """Runs complete single-camera AI pipeline on input image frame."""
    timestamp = datetime.now(timezone.utc).isoformat()

    # 1. Dumper Detection
    raw_detections = yolo_detector.detect(frame)

    # 2. Object Tracking
    tracked_detections = tracker.update(raw_detections)

    processed_detections = []

    for det in tracked_detections:
        track_id = det.get("track_id", 0)
        bbox = det["bounding_box"]
        conf = det["confidence"]

        processed_detections.append({
            "track_id": track_id,
            "class": config.DUMPER_CLASS_NAME,
            "confidence": conf,
            "bounding_box": {
                "x1": bbox["x1"],
                "y1": bbox["y1"],
                "x2": bbox["x2"],
                "y2": bbox["y2"],
                "pixel_width": bbox["width"],
                "pixel_height": bbox["height"]
            }
        })

    # 3. Fog & Weather Analysis
    fog_metrics = fog_detector.analyze(frame)
    weather_info = weather_classifier.classify(frame, fog_metrics)
    visibility_info = visibility_estimator.evaluate_visibility(fog_metrics, weather_info, processed_detections)

    # 4. Safety Risk Engine
    safety_assessment = risk_engine.evaluate_risk(processed_detections, visibility_info)

    result_payload = {
        "timestamp": timestamp,
        "camera_id": camera_id,
        "detections_count": len(processed_detections),
        "detections": processed_detections,
        "environment": visibility_info,
        "safety_assessment": safety_assessment,
        "system_info": {
            "edge_inference": True,
            "camera_only": True
        }
    }

    # Store in memory
    global latest_frame_result
    latest_frame_result = result_payload
    event_history.appendleft(result_payload)

    return result_payload

from fastapi.responses import JSONResponse, StreamingResponse

@router.get("/stream/feed")
def live_camera_feed(camera_id: int = config.DEFAULT_CAMERA_INDEX):
    """
    Returns real-time MJPEG live video stream with annotated dumper bounding boxes, weather, and safety banners.
    Pass ?camera_id=1 to target external USB camera directly or ?camera_id=0 for integrated camera.
    """
    return StreamingResponse(
        generate_live_mjpeg_stream(camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": config.PROJECT_NAME,
        "version": config.VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@router.get("/model/status")
def model_status():
    return {
        "model_name": "YOLOv8 Edge Dumper Detector",
        "target_class": config.DUMPER_CLASS_NAME,
        "class_id": config.DUMPER_CLASS_ID,
        "confidence_threshold": config.YOLO_CONF_THRESHOLD,
        "status": "LOADED_AND_READY",
        "camera_only_architecture": True,
        "offline_edge_capable": True
    }

@router.post("/detect/image")
async def detect_image(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        frame = CameraCapture.decode_image_bytes(contents)
        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid image payload")

        result = process_frame_pipeline(frame)
        return JSONResponse(content=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/detect/video")
async def detect_video(file: UploadFile = File(...)):
    """Processes uploaded video and returns summary of detection events across video frames."""
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        cap = cv2.VideoCapture()
        # Write temporary bytes processing for video
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        vcap = cv2.VideoCapture(tmp_path)
        frame_results = []
        frame_idx = 0

        while vcap.isOpened():
            ret, frame = vcap.read()
            if not ret or frame_idx > 60: # Limit processing max 60 frames in single API request
                break
            if frame_idx % 3 == 0: # Sample every 3rd frame
                res = process_frame_pipeline(frame)
                frame_results.append({
                    "frame_index": frame_idx,
                    "detections_count": res["detections_count"],
                    "risk_level": res["safety_assessment"]["risk_level"],
                    "visibility_level": res["environment"]["visibility_level"]
                })
            frame_idx += 1

        vcap.release()

        return {
            "status": "processed",
            "total_frames_analyzed": len(frame_results),
            "frame_samples": frame_results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/detections/latest")
def get_latest_detections():
    return latest_frame_result

@router.get("/detections/history")
def get_detections_history(limit: int = 20):
    history_list = list(event_history)[:limit]
    return {
        "count": len(history_list),
        "history": history_list
    }

@router.get("/environment/current")
def get_current_environment():
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": latest_frame_result.get("environment", {})
    }

@router.get("/system/status")
def get_system_status():
    return {
        "status": "ACTIVE",
        "mode": "EDGE_AI_OFFLINE",
        "active_camera_feed": "RGB_SINGLE_CAMERA",
        "distance_method": "camera_calibration_known_dimensions",
        "weather_analysis": "visual_computer_vision_classifier",
        "in_memory_event_count": len(event_history),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@router.get("/events")
def get_all_events(limit: int = 50):
    events = list(event_history)[:limit]
    return {
        "total_events": len(events),
        "events": events
    }

@router.post("/sync")
def trigger_sync():
    """Returns status indicator for synchronization."""
    return {
        "status": "SUCCESS",
        "message": "In-memory event synchronization endpoint executed successfully.",
        "synced_event_count": len(event_history),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
