"""
MineSafe AI Application Entrypoint
FastAPI web app setup with API router inclusion.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router as api_router
from location_distance_router import router as location_distance_router
from frontend_router import router as frontend_router
from config import config

app = FastAPI(
    title=config.PROJECT_NAME,
    version=config.VERSION,
    description="Camera-Only AI Dumper Detection, Distance Estimation & Weather/Fog Analysis System for Open-Cast Mines."
)

# Enable CORS for external API consumers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(api_router)
app.include_router(location_distance_router)  # GPS + Ultrasonic module
app.include_router(frontend_router)           # Web Dashboard UI

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
