"""
Routing API Routes
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from backend.agents.orchestrator import orchestrator

router = APIRouter()


class NavigationRequest(BaseModel):
    origin: str
    destination: str
    profile: Optional[str] = "driving-car"
    alternatives: Optional[int] = 3


@router.post("/navigate")
async def get_navigation(request: NavigationRequest):
    """
    Get complete navigation with multiple routes, traffic prediction, and optimization
    
    Example:
    ```json
    {
        "origin": "New York, USA",
        "destination": "Boston, USA",
        "profile": "driving-car",
        "alternatives": 3
    }
    ```
    
    Profiles: driving-car, cycling-regular, foot-walking
    """
    result = await orchestrator.process_navigation_request(
        origin=request.origin,
        destination=request.destination,
        profile=request.profile,
        alternatives=request.alternatives
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    return result


@router.get("/stats")
async def get_routing_stats():
    """Get routing agent statistics"""
    return orchestrator.routing_agent.get_stats()
