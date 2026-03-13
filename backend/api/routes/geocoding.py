"""
Geocoding API Routes
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from backend.agents.orchestrator import orchestrator

router = APIRouter()


class GeocodeRequest(BaseModel):
    address: str


class ReverseGeocodeRequest(BaseModel):
    latitude: float
    longitude: float


@router.post("/forward")
async def geocode_address(request: GeocodeRequest):
    """
    Convert address to coordinates
    
    Example:
    ```json
    {
        "address": "New York, USA"
    }
    ```
    """
    result = await orchestrator.geocoding_agent.execute({
        "action": "geocode",
        "address": request.address
    })
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    return result


@router.post("/reverse")
async def reverse_geocode(request: ReverseGeocodeRequest):
    """
    Convert coordinates to address
    
    Example:
    ```json
    {
        "latitude": 40.7128,
        "longitude": -74.0060
    }
    ```
    """
    result = await orchestrator.geocoding_agent.execute({
        "action": "reverse",
        "lat": request.latitude,
        "lon": request.longitude
    })
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    return result


@router.get("/autocomplete")
async def autocomplete(q: str = Query(..., min_length=3, description="Search query")):
    """
    Get autocomplete suggestions for places
    
    Example: /api/geocoding/autocomplete?q=New York
    """
    result = await orchestrator.get_autocomplete(q)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    return result
