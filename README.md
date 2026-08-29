# MineSafe AI – Camera-Only Dumper Detection & Fog/Visibility Safety System

A backend-only Edge AI system for open-cast mines to detect **dumpers/haul trucks**, analyze **surrounding visual weather and fog/dust conditions**, and evaluate **safety collision risk** using a **single RGB camera**.

---

## 🌟 Key Features

1. **Dumper Vehicle Detection**: Real-time detection using YOLOv8, object tracking, and person-filtering.
2. **Camera-Based Weather & Fog Analysis**: Dark Channel Prior (DCP), Laplacian edge sharpness variance, RMS contrast degradation, and visual weather classification (`clear`, `light_fog`, `moderate_fog`, `dense_fog`, `rain`, `dust_haze`, `low_light`).
3. **Safety Risk Engine**: Evaluates dumper scale, count, and fog density to output safety risk levels (`LOW`, `MODERATE`, `HIGH`, `CRITICAL`) with recommended driver actions.
4. **Edge & Offline Architecture**: Runs completely local on Edge computers without requiring internet connectivity.
5. **No Database / In-Memory Buffer**: Retains latest events in-memory (`collections.deque`) for high-speed REST API queries.
6. **Live MJPEG Camera Stream**: Real-time video streaming endpoint (`/stream/feed?camera_id=1`) with annotated bounding boxes and telemetry banners.

---

## 🛠️ Tech Stack

* **Language**: Python 3.13 / 3.x
* **AI & Object Detection**: Ultralytics YOLOv8, PyTorch
* **Computer Vision**: OpenCV (`opencv-python`), DirectShow (`cv2.CAP_DSHOW`)
* **Backend Web Framework**: FastAPI, Uvicorn, Pydantic v2
* **Tracking**: Centroid Multi-Object Tracker

---

## 🚀 Getting Started

### 1. Installation

```bash
git clone https://github.com/JayasudhanV/mindsafeai.git
cd mindsafeai
python -m pip install -r requirements.txt
```

### 2. Run the Server

```bash
python main.py
```
Or with `uvicorn`:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Root API documentation summary |
| `GET` | `/stream/feed?camera_id=1` | Live MJPEG video stream with bounding boxes and risk banner |
| `GET` | `/health` | Health check endpoint |
| `GET` | `/model/status` | Model status & configuration |
| `POST` | `/detect/image` | Process single image frame |
| `POST` | `/detect/video` | Process video file |
| `GET` | `/detections/latest` | Retrieve latest detection JSON payload |
| `GET` | `/detections/history` | Retrieve historical detection events |
| `GET` | `/environment/current` | Retrieve current fog & weather assessment |
| `GET` | `/events` | Get queued in-memory events |

---

## 📸 Interactive API Docs

Once running, navigate to:
* **Swagger UI**: `http://localhost:8000/docs`
* **Live Video Feed**: `http://localhost:8000/stream/feed?camera_id=1`
