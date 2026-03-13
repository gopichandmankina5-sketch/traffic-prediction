"""
Geocoding Agent
Converts text addresses to coordinates and vice versa
"""

from typing import Dict, Any, List
import httpx
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)


class GeocodingAgent(BaseAgent):
    """
    Agent responsible for geocoding operations:
    - Convert addresses to coordinates (geocoding)
    - Convert coordinates to addresses (reverse geocoding)
    - Provide autocomplete suggestions
    """
    
    def __init__(self, user_agent: str = "AI-Navigation-Platform/2.0"):
        super().__init__("GeocodingAgent")
        self.user_agent = user_agent
        self.nominatim_base = "https://nominatim.openstreetmap.org"
        self.cache = {}  # Simple in-memory cache
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process geocoding request
        
        Input formats:
        - {"action": "geocode", "address": "New York, USA"}
        - {"action": "reverse", "lat": 40.7128, "lon": -74.0060}
        - {"action": "autocomplete", "query": "New"}
        """
        action = input_data.get("action", "geocode")
        
        if action == "geocode":
            return await self.geocode(input_data.get("address"))
        elif action == "reverse":
            return await self.reverse_geocode(
                input_data.get("lat"),
                input_data.get("lon")
            )
        elif action == "autocomplete":
            return await self.autocomplete(input_data.get("query"))
        else:
            raise ValueError(f"Unknown action: {action}")
    
    async def geocode(self, address: str) -> Dict[str, Any]:
        """Convert address to coordinates"""
        # Check cache
        cache_key = f"geocode:{address}"
        if cache_key in self.cache:
            self.log_action("cache_hit", {"address": address})
            return self.cache[cache_key]
        
        self.log_action("geocoding", {"address": address})
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nominatim_base}/search",
                params={
                    "q": address,
                    "format": "json",
                    "limit": 1
                },
                headers={"User-Agent": self.user_agent},
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
        
        if not data:
            raise ValueError(f"Address not found: {address}")
        
        result = {
            "address": data[0].get("display_name"),
            "latitude": float(data[0].get("lat")),
            "longitude": float(data[0].get("lon")),
            "type": data[0].get("type"),
            "importance": data[0].get("importance")
        }
        
        # Cache result
        self.cache[cache_key] = result
        
        return result
    
    async def reverse_geocode(self, lat: float, lon: float) -> Dict[str, Any]:
        """Convert coordinates to address"""
        cache_key = f"reverse:{lat},{lon}"
        if cache_key in self.cache:
            self.log_action("cache_hit", {"lat": lat, "lon": lon})
            return self.cache[cache_key]
        
        self.log_action("reverse_geocoding", {"lat": lat, "lon": lon})
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nominatim_base}/reverse",
                params={
                    "lat": lat,
                    "lon": lon,
                    "format": "json"
                },
                headers={"User-Agent": self.user_agent},
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
        
        result = {
            "address": data.get("display_name"),
            "latitude": lat,
            "longitude": lon,
            "type": data.get("type"),
            "address_components": data.get("address", {})
        }
        
        # Cache result
        self.cache[cache_key] = result
        
        return result
    
    async def autocomplete(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Get autocomplete suggestions"""
        if len(query) < 3:
            return []
        
        self.log_action("autocomplete", {"query": query})
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nominatim_base}/search",
                params={
                    "q": query,
                    "format": "json",
                    "limit": limit
                },
                headers={"User-Agent": self.user_agent},
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
        
        results = [
            {
                "display_name": item.get("display_name"),
                "latitude": float(item.get("lat")),
                "longitude": float(item.get("lon")),
                "type": item.get("type"),
                "importance": item.get("importance")
            }
            for item in data
        ]
        
        return {"suggestions": results}


# Singleton instance
geocoding_agent = GeocodingAgent()
