"""
Route Optimization Agent
Calculates route scores and ranks routes by optimality
"""

from typing import Dict, Any, List
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)


class RouteOptimizationAgent(BaseAgent):
    """
    Agent responsible for route optimization:
    - Calculate route scores based on multiple factors
    - Rank routes by optimality
    - Consider congestion, time, and distance
    - Recommend best route
    """
    
    def __init__(self):
        super().__init__("RouteOptimizationAgent")
        # Weights for scoring formula
        self.weights = {
            "congestion": 0.4,
            "time": 0.35,
            "distance": 0.25
        }
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process route optimization request
        
        Input format:
        {
            "routes": [
                {
                    "route_id": 0,
                    "distance_km": 15.5,
                    "base_duration_min": 25,
                    "adjusted_duration_min": 32.5,
                    "congestion_level": "Medium",
                    "congestion_score": 55
                },
                ...
            ]
        }
        """
        routes = input_data.get("routes", [])
        
        if not routes:
            raise ValueError("No routes provided for optimization")
        
        # Calculate scores for all routes
        scored_routes = []
        for route in routes:
            score = await self.calculate_route_score(route)
            route["optimization_score"] = score
            route["rank"] = 0  # Will be set after sorting
            scored_routes.append(route)
        
        # Sort by score (lower is better)
        scored_routes.sort(key=lambda x: x["optimization_score"])
        
        # Assign ranks
        for idx, route in enumerate(scored_routes):
            route["rank"] = idx + 1
            route["recommended"] = (idx == 0)
        
        return {
            "routes": scored_routes,
            "best_route_id": scored_routes[0]["route_id"],
            "total_routes": len(scored_routes),
            "optimization_criteria": self.weights
        }
    
    async def calculate_route_score(self, route: Dict[str, Any]) -> float:
        """
        Calculate optimization score for a route
        
        Formula:
        score = (congestion_weight × congestion_normalized) + 
                (time_weight × time_normalized) + 
                (distance_weight × distance_normalized)
        
        Lower score is better
        """
        # Normalize congestion (0-100 scale)
        congestion_score = route.get("congestion_score", 50)
        congestion_normalized = congestion_score / 100
        
        # Normalize time (assuming max reasonable time is 120 min)
        time_min = route.get("adjusted_duration_min", route.get("base_duration_min", 0))
        time_normalized = min(time_min / 120, 1.0)
        
        # Normalize distance (assuming max reasonable distance is 100 km)
        distance_km = route.get("distance_km", 0)
        distance_normalized = min(distance_km / 100, 1.0)
        
        # Calculate weighted score
        score = (
            self.weights["congestion"] * congestion_normalized +
            self.weights["time"] * time_normalized +
            self.weights["distance"] * distance_normalized
        )
        
        # Scale to 0-100 for readability
        final_score = round(score * 100, 2)
        
        self.log_action("route_scored", {
            "route_id": route.get("route_id"),
            "score": final_score,
            "congestion": congestion_score,
            "time": time_min,
            "distance": distance_km
        })
        
        return final_score
    
    def update_weights(self, congestion: float, time: float, distance: float):
        """
        Update optimization weights
        Weights must sum to 1.0
        """
        total = congestion + time + distance
        self.weights = {
            "congestion": congestion / total,
            "time": time / total,
            "distance": distance / total
        }
        self.log_action("weights_updated", self.weights)


# Singleton instance
route_optimization_agent = RouteOptimizationAgent()
