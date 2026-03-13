"""
Analytics API Routes
"""

from fastapi import APIRouter
from backend.agents.orchestrator import orchestrator

router = APIRouter()


@router.get("/agents")
async def get_agent_stats():
    """Get statistics for all AI agents"""
    return orchestrator.get_stats()


@router.get("/health")
async def health_check():
    """System health check"""
    stats = orchestrator.get_stats()
    
    return {
        "status": "healthy",
        "agents": {
            "geocoding": stats["agents"]["geocoding"]["success_rate"],
            "routing": stats["agents"]["routing"]["success_rate"],
            "traffic_prediction": stats["agents"]["traffic_prediction"]["success_rate"],
            "route_optimization": stats["agents"]["route_optimization"]["success_rate"]
        },
        "total_requests": stats["orchestrator"]["total_requests"]
    }
