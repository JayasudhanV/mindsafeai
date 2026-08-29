"""
Camera Capture Module
Handles live camera stream, RTSP feeds, video files, and single image frames.
"""

import cv2
import numpy as np
from typing import Optional, Generator, Union
from config import config

class CameraCapture:
    def __init__(self, source: Union[int, str] = config.DEFAULT_CAMERA_INDEX):
        """
        source can be an integer (USB webcam index), video file path, or RTSP URL.
        """
        self.source = source
        self.cap: Optional[cv2.VideoCapture] = None

    def open(self) -> bool:
        if isinstance(self.source, int):
            # On Windows, cv2.CAP_DSHOW explicitly targets distinct physical USB camera indices
            self.cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
            if self.cap.isOpened():
                return True
            # Fallback to MSMF / default
            self.cap = cv2.VideoCapture(self.source)
            return self.cap.isOpened()
        else:
            self.cap = cv2.VideoCapture(self.source)
            return self.cap.isOpened()

    def read_frame(self) -> Optional[np.ndarray]:
        if self.cap is None or not self.cap.isOpened():
            if not self.open():
                return None
        ret, frame = self.cap.read()
        if not ret:
            return None
        return frame

    def release(self):
        if self.cap and self.cap.isOpened():
            self.cap.release()

    def stream_frames(self) -> Generator[np.ndarray, None, None]:
        if not self.open():
            return
        try:
            while self.cap and self.cap.isOpened():
                ret, frame = self.cap.read()
                if not ret:
                    break
                yield frame
        finally:
            self.release()

    @staticmethod
    def decode_image_bytes(image_bytes: bytes) -> Optional[np.ndarray]:
        """Convert uploaded image raw bytes into an OpenCV BGR numpy array."""
        nparr = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return frame
