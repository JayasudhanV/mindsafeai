"""
Object Tracker Module
Tracks objects across consecutive video frames maintaining persistent track IDs (ByteTrack/Centroid approach).
"""

import numpy as np
from typing import List, Dict, Any

class SimpleCentroidTracker:
    def __init__(self, max_disappeared: int = 15):
        self.next_object_id = 1
        self.objects: Dict[int, np.ndarray] = {}  # track_id -> centroid (x, y)
        self.bbox_history: Dict[int, Dict[str, int]] = {}
        self.disappeared: Dict[int, int] = {}
        self.max_disappeared = max_disappeared

    def update(self, detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Assigns track_id to input detections based on centroid Euclidean distance matching.
        """
        if len(detections) == 0:
            for object_id in list(self.disappeared.keys()):
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self._deregister(object_id)
            return []

        input_centroids = np.zeros((len(detections), 2), dtype="int")
        for i, det in enumerate(detections):
            bbox = det["bounding_box"]
            cx = int((bbox["x1"] + bbox["x2"]) / 2.0)
            cy = int((bbox["y1"] + bbox["y2"]) / 2.0)
            input_centroids[i] = (cx, cy)

        if len(self.objects) == 0:
            for i in range(0, len(input_centroids)):
                self._register(input_centroids[i], detections[i]["bounding_box"])
                detections[i]["track_id"] = self.next_object_id - 1
        else:
            object_ids = list(self.objects.keys())
            object_centroids = list(self.objects.values())

            # Compute Euclidean distances between existing object centroids and new input centroids
            D = np.linalg.norm(np.array(object_centroids)[:, np.newaxis] - input_centroids, axis=2)
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]

            used_rows = set()
            used_cols = set()

            for (row, col) in zip(rows, cols):
                if row in used_rows or col in used_cols:
                    continue

                if D[row, col] > 150: # Threshold in pixels for association
                    continue

                object_id = object_ids[row]
                self.objects[object_id] = input_centroids[col]
                self.bbox_history[object_id] = detections[col]["bounding_box"]
                self.disappeared[object_id] = 0
                detections[col]["track_id"] = object_id

                used_rows.add(row)
                used_cols.add(col)

            unused_rows = set(range(0, D.shape[0])).difference(used_rows)
            unused_cols = set(range(0, D.shape[1])).difference(used_cols)

            for row in unused_rows:
                object_id = object_ids[row]
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self._deregister(object_id)

            for col in unused_cols:
                self._register(input_centroids[col], detections[col]["bounding_box"])
                detections[col]["track_id"] = self.next_object_id - 1

        return detections

    def _register(self, centroid: np.ndarray, bbox: Dict[str, int]):
        self.objects[self.next_object_id] = centroid
        self.bbox_history[self.next_object_id] = bbox
        self.disappeared[self.next_object_id] = 0
        self.next_object_id += 1

    def _deregister(self, object_id: int):
        del self.objects[object_id]
        del self.bbox_history[object_id]
        del self.disappeared[object_id]
