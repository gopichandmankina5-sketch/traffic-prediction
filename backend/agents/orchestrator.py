"""
Agent Orchestrator
Coordinates all AI agents to process complex requests
"""

from typing import Dict, Any, List
from datetime import datetime
import logging
from .geocoding_agent import geocoding_agent
from .routing_agent import routing_agent
from .traffic_prediction_agent import traffic_prediction_agent
from .route_optimization_agent import route_optimization_agent

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    Orchestrates multiple AI agents to handle complex navigation requests.
    
    Flow:
    1. Geocode origin and destination
    2. Fetch multiple routes
    3. Predict traffic for each route
    4. Optimize and rank routes
    5. Return comprehensive results
    """
    
    def __init__(self):
        self.geocoding_agent = geocoding_agent
        self.routing_agent = routing_agent
        self.traffic_agent = traffic_prediction_agent
        self.optimization_agent = route_optimization_agent
        self.request_count = 0
        logger.info("🎭 Agent Orchestrator initialized")
    
    async def process_navigation_request(
        self,
        origin: str,
        destination: str,
        profile: str = "driving-car",
        alternatives: int = 3
    ) -> Dict[str, Any]:
        """
        Process complete navigation request through all agents
        
        Args:
            origin: Origin address or coordinates
            destination: Destination address or coordinates
            profile: Vehicle profile (driving-car, cycling-regular, foot-walking)
            alternatives: Number of alternative routes
        """
        self.request_count += 1
        start_time = datetime.utcnow()
        
        logger.info(f"🎯 Processing navigation request #{self.request_count}")
        logger.info(f"   Origin: {origin}")
        logger.info(f"   Destination: {destination}")
        
        try:
            # Step 1: Geocode origin
            logger.info("📍 Step 1: Geocoding origin...")
            origin_result = await self.geocoding_agent.execute({
                "action": "geocode",
                "address": origin
            })
            
            if not origin_result["success"]:
                raise ValueError(f"Failed to geocode origin: {origin_result.get('error')}")
            
            origin_data = origin_result["data"]
            
            # Step 2: Geocode destination
            logger.info("📍 Step 2: Geocoding destination...")
            dest_result = await self.geocoding_agent.execute({
                "action": "geocode",
                "address": destination
            })
            
            if not dest_result["success"]:
                raise ValueError(f"Failed to geocode destination: {dest_result.get('error')}")
            
            dest_data = dest_result["data"]
            
            # Step 3: Fetch routes
            logger.info("🛣️  Step 3: Fetching routes...")
            routing_result = await self.routing_agent.execute({
                "start_lat": origin_data["latitude"],
                "start_lon": origin_data["longitude"],
                "end_lat": dest_data["latitude"],
                "end_lon": dest_data["longitude"],
                "profile": profile,
                "alternatives": alternatives
            })
            
            if not routing_result["success"]:
                raise ValueError(f"Failed to fetch routes: {routing_result.get('error')}")
            
            routes_data = routing_result["data"]
            
            # Step 4: Predict traffic for each route
            logger.info("🚦 Step 4: Predicting traffic...")
            current_time = datetime.now()
            
            enhanced_routes = []
            for route in routes_data["routes"]:
                prediction_result = await self.traffic_agent.execute({
                    "route_id": route["route_id"],
                    "distance_km": route["distance_km"],
                    "base_duration_min": route["duration_min"],
                    "day_of_week": current_time.weekday(),
                    "hour_of_day": current_time.hour,
                    "location": origin,
                    "avg_speed_kmh": (route["distance_km"] / (route["duration_min"] / 60)) if route["duration_min"] > 0 else 40
                })
                
                if prediction_result["success"]:
                    # Merge route and prediction data
                    enhanced_route = {**route, **prediction_result["data"]}
                    enhanced_routes.append(enhanced_route)
                else:
                    # Use route without prediction
                    enhanced_routes.append(route)
            
            # Step 5: Optimize and rank routes
            logger.info("⚡ Step 5: Optimizing routes...")
            optimization_result = await self.optimization_agent.execute({
                "routes": enhanced_routes
            })
            
            if not optimization_result["success"]:
                raise ValueError(f"Failed to optimize routes: {optimization_result.get('error')}")
            
            optimized_data = optimization_result["data"]
            
            # Compile final result
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            result = {
                "success": True,
                "origin": {
                    "address": origin_data["address"],
                    "latitude": origin_data["latitude"],
                    "longitude": origin_data["longitude"]
                },
                "destination": {
                    "address": dest_data["address"],
                    "latitude": dest_data["latitude"],
                    "longitude": dest_data["longitude"]
                },
                "routes": optimized_data["routes"],
                "best_route_id": optimized_data["best_route_id"],
                "total_routes": optimized_data["total_routes"],
                "profile": profile,
                "processing_time_seconds": round(duration, 2),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            logger.info(f"✅ Navigation request completed in {duration:.2f}s")
            logger.info(f"   Found {result['total_routes']} routes")
            logger.info(f"   Best route: #{result['best_route_id']}")
            
            return result
            
        except Exception as e:
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.error(f"❌ Navigation request failed: {str(e)}", exc_info=True)
            
            return {
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__,
                "processing_time_seconds": round(duration, 2),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def get_autocomplete(self, query: str) -> Dict[str, Any]:
        """Get autocomplete suggestions"""
        result = await self.geocoding_agent.execute({
            "action": "autocomplete",
            "query": query
        })
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics for all agents"""
        return {
            "orchestrator": {
                "total_requests": self.request_count
            },
            "agents": {
                "geocoding": self.geocoding_agent.get_stats(),
                "routing": self.routing_agent.get_stats(),
                "traffic_prediction": self.traffic_agent.get_stats(),
                "route_optimization": self.optimization_agent.get_stats()
            }
        }


# Singleton instance
orchestrator = AgentOrchestrator()
