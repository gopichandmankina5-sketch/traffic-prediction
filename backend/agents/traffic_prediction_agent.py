"""
Traffic Prediction Agent
Uses ML model to predict traffic congestion levels
"""

from typing import Dict, Any
import pandas as pd
import joblib
from datetime import datetime
from pathlib import Path
from .base_agent import BaseAgent
import logging
import numpy as np

logger = logging.getLogger(__name__)


class TrafficPredictionAgent(BaseAgent):
    """
    Agent responsible for traffic prediction:
    - Load historical traffic data
    - Use ML model for congestion prediction
    - Predict Low/Medium/High traffic levels
    - Time-series forecasting
    """
    
    def __init__(self, model_path: str = "ml/traffic_model.pkl"):
        super().__init__("TrafficPredictionAgent")
        self.model_path = Path(model_path)
        self.model = None
        self.historical_data = None
        self._load_model()
        self._load_historical_data()
    
    def _load_model(self):
        """Load ML model"""
        try:
            if self.model_path.exists():
                self.model = joblib.load(self.model_path)
                self.log_action("model_loaded", {"path": str(self.model_path)})
            else:
                logger.warning(f"Model not found at {self.model_path}, using rule-based prediction")
                self.model = None
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.model = None
    
    def _load_historical_data(self):
        """Load historical traffic data"""
        try:
            data_path = Path("data/historical/historical_traffic.csv")
            if data_path.exists():
                self.historical_data = pd.read_csv(data_path)
                self.log_action("historical_data_loaded", {"rows": len(self.historical_data)})
            else:
                logger.warning("Historical data not found")
                self.historical_data = None
        except Exception as e:
            logger.error(f"Failed to load historical data: {e}")
            self.historical_data = None
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process traffic prediction request
        
        Input format:
        {
            "route_id": 0,
            "distance_km": 15.5,
            "base_duration_min": 25,
            "day_of_week": 1,  # 0=Monday, 6=Sunday
            "hour_of_day": 17,  # 0-23
            "location": "Downtown",
            "avg_speed_kmh": 45
        }
        """
        # Extract features
        day_of_week = input_data.get("day_of_week", datetime.now().weekday())
        hour_of_day = input_data.get("hour_of_day", datetime.now().hour)
        avg_speed = input_data.get("avg_speed_kmh", 40)
        distance = input_data.get("distance_km", 0)
        location = input_data.get("location", "Unknown")
        
        # Get historical congestion
        historical_congestion = self._get_historical_congestion(
            location, day_of_week, hour_of_day
        )
        
        # Predict congestion
        if self.model:
            prediction = await self._ml_prediction(
                day_of_week, hour_of_day, avg_speed, historical_congestion
            )
        else:
            prediction = await self._rule_based_prediction(
                day_of_week, hour_of_day, avg_speed, historical_congestion
            )
        
        # Calculate adjusted ETA
        congestion_factor = self._get_congestion_factor(prediction["level"])
        adjusted_duration = input_data.get("base_duration_min", 0) * congestion_factor
        
        return {
            "route_id": input_data.get("route_id"),
            "congestion_level": prediction["level"],
            "congestion_score": prediction["score"],
            "confidence": prediction["confidence"],
            "base_duration_min": input_data.get("base_duration_min"),
            "adjusted_duration_min": round(adjusted_duration, 1),
            "congestion_factor": congestion_factor,
            "peak_hour": self._is_peak_hour(hour_of_day),
            "historical_avg": historical_congestion
        }
    
    async def _ml_prediction(
        self,
        day_of_week: int,
        hour_of_day: int,
        avg_speed: float,
        historical_congestion: float
    ) -> Dict[str, Any]:
        """ML-based prediction"""
        features = np.array([[day_of_week, hour_of_day, avg_speed, historical_congestion]])
        
        try:
            prediction = self.model.predict(features)[0]
            probabilities = self.model.predict_proba(features)[0]
            
            # Map prediction to level
            level_map = {0: "Low", 1: "Medium", 2: "High"}
            level = level_map.get(prediction, "Medium")
            
            return {
                "level": level,
                "score": float(prediction),
                "confidence": float(max(probabilities))
            }
        except Exception as e:
            logger.error(f"ML prediction failed: {e}")
            return await self._rule_based_prediction(
                day_of_week, hour_of_day, avg_speed, historical_congestion
            )
    
    async def _rule_based_prediction(
        self,
        day_of_week: int,
        hour_of_day: int,
        avg_speed: float,
        historical_congestion: float
    ) -> Dict[str, Any]:
        """Rule-based prediction fallback"""
        score = 0
        
        # Peak hour check (7-9 AM, 5-7 PM)
        if hour_of_day in [7, 8, 17, 18]:
            score += 30
        elif hour_of_day in [9, 10, 16, 19]:
            score += 20
        
        # Weekday vs weekend
        if day_of_week < 5:  # Weekday
            score += 20
        else:  # Weekend
            score += 5
        
        # Speed factor
        if avg_speed < 20:
            score += 40
        elif avg_speed < 40:
            score += 25
        elif avg_speed < 60:
            score += 10
        
        # Historical factor
        score += historical_congestion * 0.5
        
        # Determine level
        if score >= 70:
            level = "High"
        elif score >= 40:
            level = "Medium"
        else:
            level = "Low"
        
        return {
            "level": level,
            "score": min(score, 100),
            "confidence": 0.75  # Rule-based has moderate confidence
        }
    
    def _get_historical_congestion(
        self,
        location: str,
        day_of_week: int,
        hour_of_day: int
    ) -> float:
        """Get historical congestion from data"""
        if self.historical_data is None:
            return 50.0  # Default
        
        try:
            # Filter data
            filtered = self.historical_data[
                (self.historical_data['Day'].str.lower() == self._get_day_name(day_of_week).lower()) &
                (self.historical_data['Time'].str.startswith(f"{hour_of_day:02d}:"))
            ]
            
            if not filtered.empty:
                avg_count = filtered['Vehicle Count'].mean()
                # Normalize to 0-100 scale
                return min(avg_count / 10, 100)
            
            return 50.0
        except Exception as e:
            logger.error(f"Error getting historical congestion: {e}")
            return 50.0
    
    def _get_day_name(self, day_of_week: int) -> str:
        """Convert day number to name"""
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        return days[day_of_week]
    
    def _is_peak_hour(self, hour: int) -> bool:
        """Check if hour is peak traffic time"""
        return hour in [7, 8, 9, 17, 18, 19]
    
    def _get_congestion_factor(self, level: str) -> float:
        """Get congestion multiplier for ETA calculation"""
        factors = {
            "Low": 1.0,
            "Medium": 1.3,
            "High": 1.7
        }
        return factors.get(level, 1.0)


# Singleton instance
traffic_prediction_agent = TrafficPredictionAgent()
