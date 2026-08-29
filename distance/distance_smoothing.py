"""
Distance Smoothing Module
Stabilizes single-frame distance estimations across temporal windows using Exponential Moving Average per track_id.
"""

from typing import Dict, List
from collections import defaultdict, deque
from config import config

class DistanceSmoother:
    def __init__(self, window_size: int = config.SMOOTHING_WINDOW_SIZE, alpha: float = 0.3):
        self.window_size = window_size
        self.alpha = alpha  # Exponential smoothing factor
        self.history: Dict[int, deque] = defaultdict(lambda: deque(maxlen=window_size))
        self.smoothed_values: Dict[int, float] = {}

    def smooth(self, track_id: int, raw_distance: float) -> float:
        """
        Applies exponential moving average to distance for given track_id.
        """
        self.history[track_id].append(raw_distance)
        
        if track_id not in self.smoothed_values:
            smoothed = raw_distance
        else:
            smoothed = self.alpha * raw_distance + (1 - self.alpha) * self.smoothed_values[track_id]

        self.smoothed_values[track_id] = smoothed
        return round(smoothed, 2)

    def cleanup(self, active_track_ids: List[int]):
        """Removes historical buffers for lost track IDs."""
        inactive_ids = set(self.history.keys()) - set(active_track_ids)
        for tid in inactive_ids:
            del self.history[tid]
            if tid in self.smoothed_values:
                del self.smoothed_values[tid]
