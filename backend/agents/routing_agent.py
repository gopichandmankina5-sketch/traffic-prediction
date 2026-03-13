"""
Routing Agent
Fetches multiple route alternatives using OpenRouteService API
"""

from typing import Dict, Any, List, Optional
import httpx
from .base_agent import BaseAgent
import logging
import polyline

logger = logging.getLogger(__name__)


class RoutingAgent(BaseAgent):
    """
    Agent responsible for route calculations:
    - Fetch multiple route alternatives
    - Parse route geometry (polylines)
    - Calculate distance and base duration
    - Support different vehicle profiles
    """
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__("RoutingAgent")
        self.api_key = api_key or "5b3ce3597851110001cf6248YOUR_KEY_HERE"  # Replace with actual key
        self.ors_base = "https://api.openrouteservice.org/v2/directions"
        self.cache = {}
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process routing request
        
        Input format:
        {
            "start_lat": 40.7128,
            "start_lon": -74.0060,
            "end_lat": 40.7589,
            "end_lon": -73.9851,
            "profile": "driving-car",  # or "cycling-regular", "foot-walking"
            "alternatives": 3
        }
        """
        start_coords = [input_data.get("start_lon"), input_data.get("start_lat")]
        end_coords = [input_data.get("end_lon"), input_data.get("end_lat")]
        profile = input_data.get("profile", "driving-car")
        alternatives = input_data.get("alternatives", 3)
        
        return await self.get_routes(start_coords, end_coords, profile, alternatives)
    
    async def get_routes(
        self,
        start: List[float],
        end: List[float],
        profile: str = "driving-car",
        alternatives: int = 3
    ) -> Dict[str, Any]:
        """
        Get multiple route alternatives
        
        Args:
            start: [longitude, latitude]
            end: [longitude, latitude]
            profile: Vehicle profile (driving-car, cycling-regular, foot-walking)
            alternatives: Number of alternative routes (max 3)
        """
        cache_key = f"route:{start[0]},{start[1]}:{end[0]},{end[1]}:{profile}"
        if cache_key in self.cache:
            self.log_action("cache_hit", {"start": start, "end": end})
            return self.cache[cache_key]
        
        self.log_action("fetching_routes", {
            "start": start,
            "end": end,
            "profile": profile,
            "alternatives": alternatives
        })
        
        # Prepare request
        url = f"{self.ors_base}/{profile}/geojson"
        headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json"
        }
        body = {
            "coordinates": [start, end],
            "alternative_routes": {
                "target_count": min(alternatives, 3),
                "weight_factor": 1.4,
                "share_factor": 0.6
            },
            "instructions": True,
            "elevation": False
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                headers=headers,
                json=body,
                timeout=15.0
            )
            response.raise_for_status()
            data = response.json()
        
        # Parse routes
        routes = []
        for idx, feature in enumerate(data.get("features", [])):
            properties = feature.get("properties", {})
            summary = properties.get("summary", {})
            geometry = feature.get("geometry", {})
            
            route = {
                "route_id": idx,
                "distance_km": round(summary.get("distance", 0) / 1000, 2),
                "duration_min": round(summary.get("duration", 0) / 60, 1),
                "geometry": geometry.get("coordinates", []),
                "steps": self._parse_steps(properties.get("segments", [])),
                "color": self._get_route_color(idx)
            }
            routes.append(route)
        
        result = {
            "routes": routes,
            "total_routes": len(routes),
            "profile": profile
        }
        
        # Cache result
        self.cache[cache_key] = result
        
        return result
    
    def _parse_steps(self, segments: List[Dict]) -> List[Dict[str, Any]]:
        """Parse turn-by-turn directions"""
        steps = []
        for segment in segments:
            for step in segment.get("steps", []):
                steps.append({
                    "instruction": step.get("instruction"),
                    "distance_m": step.get("distance"),
                    "duration_s": step.get("duration"),
                    "type": step.get("type"),
                    "name": step.get("name", "")
                })
        return steps
    
    def _get_route_color(self, index: int) -> str:
        """Get color for route visualization"""
        colors = ["#3b82f6", "#f97316", "#8b5cf6", "#10b981", "#ef4444"]
        return colors[index % len(colors)]
    
    async def calculate_eta(
        self,
        distance_km: float,
        avg_speed_kmh: float,
        congestion_factor: float = 1.0
    ) -> float:
        """
        Calculate estimated time of arrival
        
        Args:
            distance_km: Distance in kilometers
            avg_speed_kmh: Average speed in km/h
            congestion_factor: Multiplier for congestion (1.0 = no congestion, 1.5 = heavy)
        """
        if avg_speed_kmh <= 0:
            avg_speed_kmh = 40  # Default speed
        
        base_time_hours = distance_km / avg_speed_kmh
        adjusted_time_hours = base_time_hours * congestion_factor
        
        return round(adjusted_time_hours * 60, 1)  # Convert to minutes


# Singleton instance
routing_agent = RoutingAgent()
