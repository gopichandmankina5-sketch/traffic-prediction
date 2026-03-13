"""
Live Tracking API Routes
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Any

router = APIRouter()


class TrackingSession(BaseModel):
    route_id: int
    route_geometry: List[List[float]]
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float


# In-memory tracking sessions (use Redis in production)
tracking_sessions: Dict[str, Dict[str, Any]] = {}


@router.post("/start")
async def start_tracking(session: TrackingSession):
    """
    Start a live tracking session
    
    Example:
    ```json
    {
        "route_id": 0,
        "route_geometry": [[lon1, lat1], [lon2, lat2], ...],
        "start_lat": 40.7128,
        "start_lon": -74.0060,
        "end_lat": 40.7589,
        "end_lon": -73.9851
    }
    ```
    """
    session_id = f"session_{len(tracking_sessions) + 1}"
    
    tracking_sessions[session_id] = {
        "session_id": session_id,
        "route_id": session.route_id,
        "route_geometry": session.route_geometry,
        "current_position": {"lat": session.start_lat, "lon": session.start_lon},
        "destination": {"lat": session.end_lat, "lon": session.end_lon},
        "started_at": "now",
        "status": "active"
    }
    
    return {
        "success": True,
        "session_id": session_id,
        "message": "Tracking session started"
    }


@router.get("/session/{session_id}")
async def get_tracking_session(session_id: str):
    """Get tracking session details"""
    if session_id not in tracking_sessions:
        return {"success": False, "error": "Session not found"}
    
    return {
        "success": True,
        "session": tracking_sessions[session_id]
    }


@router.post("/update/{session_id}")
async def update_position(session_id: str, lat: float, lon: float):
    """Update current position in tracking session"""
    if session_id not in tracking_sessions:
        return {"success": False, "error": "Session not found"}
    
    tracking_sessions[session_id]["current_position"] = {"lat": lat, "lon": lon}
    
    return {
        "success": True,
        "session_id": session_id,
        "current_position": tracking_sessions[session_id]["current_position"]
    }


@router.delete("/stop/{session_id}")
async def stop_tracking(session_id: str):
    """Stop tracking session"""
    if session_id in tracking_sessions:
        tracking_sessions[session_id]["status"] = "completed"
        return {"success": True, "message": "Tracking session stopped"}
    
    return {"success": False, "error": "Session not found"}
