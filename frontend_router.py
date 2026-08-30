"""
frontend_router.py
===================
Isolated router to serve the MineSafe AI Operations & Safety Dashboard.
Serves the static index.html at GET /dashboard, GET /ui, and GET /
"""

import os
from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse

router = APIRouter(tags=["Frontend Dashboard"])

INDEX_PATH = os.path.join(os.path.dirname(__file__), "static", "index.html")


@router.get(
    "/dashboard",
    response_class=HTMLResponse,
    response_model=None,
    summary="MineSafe AI Operations Dashboard",
)
@router.get(
    "/ui",
    response_class=HTMLResponse,
    response_model=None,
    include_in_schema=False,
)
@router.get(
    "/",
    response_class=HTMLResponse,
    response_model=None,
    summary="MineSafe AI Operations Dashboard",
)
def serve_dashboard():
    if os.path.exists(INDEX_PATH):
        return FileResponse(INDEX_PATH)
    return HTMLResponse("<h1>MineSafe AI Dashboard</h1><p>static/index.html missing</p>")
