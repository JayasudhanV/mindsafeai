"""
Checkerboard Calibration Generator
Generates a printable checkerboard pattern image to calibrate focal length and intrinsic parameters.
"""

import cv2
import numpy as np
import os

def generate_checkerboard(rows: int = 9, cols: int = 6, square_size_px: int = 80, output_path: str = "calibration/checkerboard_pattern.png"):
    width = cols * square_size_px
    height = rows * square_size_px
    image = np.zeros((height, width), dtype=np.uint8)

    for i in range(rows):
        for j in range(cols):
            if (i + j) % 2 == 0:
                image[i*square_size_px:(i+1)*square_size_px, j*square_size_px:(j+1)*square_size_px] = 255

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    cv2.imwrite(output_path, image)
    print(f"Saved checkerboard target to {output_path}")

if __name__ == "__main__":
    generate_checkerboard()
