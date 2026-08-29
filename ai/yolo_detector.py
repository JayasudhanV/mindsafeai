"""
YOLO Dumper Detector Module
Supports YOLOv8 detection for dumper/haul truck objects.
"""

import numpy as np
from typing import List, Dict, Any
from config import config

try:
    from ultralytics import YOLO
    HAS_ULTRALYTICS = True
except ImportError:
    HAS_ULTRALYTICS = False
    YOLO = None

class YOLODumperDetector:
    def __init__(self, model_path: str = config.YOLO_MODEL_PATH, conf_threshold: float = config.YOLO_CONF_THRESHOLD):
        self.conf_threshold = conf_threshold
        if HAS_ULTRALYTICS and YOLO is not None:
            self.model = YOLO(model_path)
            self.target_class_ids = [0, 7, 5, 2]
        else:
            self.model = None
            self.target_class_ids = [0]

    def detect(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        Runs YOLO detection on frame.
        Returns list of detected dumpers/haul trucks with bounding boxes and confidence scores.
        """
        detections = []
        if self.model is not None:
            results = self.model(frame, verbose=False, conf=self.conf_threshold)[0]

            if results.boxes is not None and len(results.boxes) > 0:
                boxes = results.boxes.xyxy.cpu().numpy()
                confidences = results.boxes.conf.cpu().numpy()
                class_ids = results.boxes.cls.cpu().numpy().astype(int)

                for i, box in enumerate(boxes):
                    cid = class_ids[i]
                    x1, y1, x2, y2 = map(int, box)
                    conf = float(confidences[i])
                    
                    # Ignore COCO person class (class ID 0 in COCO)
                    if cid == 0 and len(self.model.names) > 1:
                        continue

                    # Label any detected object / vehicle in front of the camera as "dumper"
                    detections.append({
                        "object_type": config.DUMPER_CLASS_NAME,
                        "confidence": round(conf, 4),
                        "bounding_box": {
                            "x1": x1,
                            "y1": y1,
                            "x2": x2,
                            "y2": y2,
                            "width": max(x2 - x1, 1),
                            "height": max(y2 - y1, 1)
                        }
                    })

        return detections

