"""
Camera Calibration Module
Estimates focal length, camera matrix, and lens distortion parameters using checkerboard patterns.
"""

import cv2
import numpy as np
import json
import os
from typing import Tuple, Dict, Any, Optional

class CameraCalibration:
    def __init__(self, calibration_file: str = "calibration/calibration_data.json"):
        self.calibration_file = calibration_file
        self.camera_matrix: Optional[np.ndarray] = None
        self.dist_coeffs: Optional[np.ndarray] = None
        self.focal_length_px: float = 1000.0
        self.load_calibration()

    def load_calibration(self) -> bool:
        if os.path.exists(self.calibration_file):
            try:
                with open(self.calibration_file, 'r') as f:
                    data = json.load(f)
                    self.camera_matrix = np.array(data["camera_matrix"])
                    self.dist_coeffs = np.array(data["dist_coeffs"])
                    self.focal_length_px = float(data.get("focal_length_px", self.camera_matrix[0, 0]))
                    return True
            except Exception:
                pass
        
        # Default fallback matrix
        self.camera_matrix = np.array([[1000.0, 0, 640.0],
                                       [0, 1000.0, 360.0],
                                       [0, 0, 1.0]], dtype=np.float32)
        self.dist_coeffs = np.zeros(5, dtype=np.float32)
        self.focal_length_px = 1000.0
        return False

    def calibrate_from_checkerboard(self, images: list[np.ndarray], pattern_size: Tuple[int, int] = (9, 6), square_size_mm: float = 25.0) -> Dict[str, Any]:
        """
        Calibrates camera using a series of checkerboard images.
        """
        objp = np.zeros((pattern_size[0] * pattern_size[1], 3), np.float32)
        objp[:, :2] = np.mgrid[0:pattern_size[0], 0:pattern_size[1]].T.reshape(-1, 2) * square_size_mm

        objpoints = []
        imgpoints = []
        img_shape = None

        for img in images:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            img_shape = gray.shape[::-1]
            ret, corners = cv2.findChessboardCorners(gray, pattern_size, None)
            if ret:
                objpoints.append(objp)
                imgpoints.append(corners)

        if len(objpoints) > 0 and img_shape is not None:
            ret, mtx, dist, rvecs, tvecs = cv2.calibrateCamera(objpoints, imgpoints, img_shape, None, None)
            if ret:
                self.camera_matrix = mtx
                self.dist_coeffs = dist
                self.focal_length_px = float(mtx[0, 0])

                os.makedirs(os.path.dirname(self.calibration_file), exist_ok=True)
                calib_data = {
                    "camera_matrix": mtx.tolist(),
                    "dist_coeffs": dist.tolist(),
                    "focal_length_px": self.focal_length_px,
                    "reprojection_error": float(ret)
                }
                with open(self.calibration_file, 'w') as f:
                    json.dump(calib_data, f, indent=2)

                return calib_data

        return {"error": "Calibration failed or insufficient corners detected"}
