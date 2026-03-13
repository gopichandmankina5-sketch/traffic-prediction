from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from backend.services import prediction_service

router = APIRouter()

class TrafficPredictionRequest(BaseModel):
    location: Optional[str] = "Unknown"
    day: Optional[str] = None
    time: Optional[str] = None
    weather: Optional[str] = "clear"
    vehicle: Optional[str] = "driving"
    vehicle_count: Optional[int] = 300
    avg_speed: Optional[float] = 40

class HazardRequest(BaseModel):
    path: List[List[float]]
    weather: str
    time: str
    volume: int
    travel_mode: Optional[str] = "driving"

@router.post("/predict")
async def predict_traffic(request: TrafficPredictionRequest):
    """
    Predict traffic congestion for a route
    """
    # Map request to prediction service format
    data = request.dict()
    
    # Defaults
    now = datetime.now()
    if not data.get("day"):
        data["day"] = now.strftime("%A")
    if not data.get("time"):
        data["time"] = now.strftime("%H:%M")
        
    try:
        result = prediction_service.predict_traffic(data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/route_hazards")
async def route_hazards(request: HazardRequest):
    """
    Scans internal route waypoints for localized risk spikes.
    """
    try:
        hazards = prediction_service.predict_route_hazards(
            request.path, 
            request.weather, 
            request.time, 
            request.volume,
            travel_mode=request.travel_mode
        )
        return {"hazards": hazards}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/signal_optimize")
async def signal_optimize(request: Request):
    """
    Placeholder for AI Traffic Signal Controller (Demo)
    """
    return {
        "success": True,
        "optimized_phase_duration": "45s",
        "dynamic_green_wave": "Enabled",
        "reduction_in_delay": "18%",
        "ai_confidence": "92%"
    }

@router.get("/stats")
async def get_prediction_stats():
    """Get traffic prediction analytics metadata"""
    from backend.models.traffic_prediction import get_model_metadata
    return get_model_metadata()
