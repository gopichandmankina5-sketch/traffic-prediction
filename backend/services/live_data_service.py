import random
import time
from datetime import datetime
from models.traffic_prediction import predict_congestion

# Simulated city corridors across major Indian cities
CORRIDORS = [
    {"id": 1, "name": "Delhi (NCR)", "base_volume": 1200, "coords": [28.6139, 77.2090]},
    {"id": 2, "name": "Mumbai (Western)", "base_volume": 1500, "coords": [19.0760, 72.8777]},
    {"id": 3, "name": "Bangalore (Silk Board)", "base_volume": 1400, "coords": [12.9716, 77.5946]},
    {"id": 4, "name": "Hyderabad (HITEC City)", "base_volume": 1100, "coords": [17.3850, 78.4867]},
    {"id": 5, "name": "Chennai (Mount Road)", "base_volume": 1000, "coords": [13.0827, 80.2707]},
    {"id": 6, "name": "Kolkata (Howrah)", "base_volume": 900, "coords": [22.5726, 88.3639]},
    {"id": 7, "name": "Pune (Expressway)", "base_volume": 1000, "coords": [18.5204, 73.8567]},
    {"id": 8, "name": "Ahmedabad (Sarkhej)", "base_volume": 850, "coords": [23.0225, 72.5714]},
    {"id": 9, "name": "Jaipur (MI Road)", "base_volume": 750, "coords": [26.9124, 75.7873]},
    {"id": 10, "name": "Lucknow (Charbagh)", "base_volume": 800, "coords": [26.8467, 80.9462]}
]

def get_current_traffic(target_hour=None):
    """
    Simulates real-time or predicted traffic data based on time of day.
    """
    now = datetime.now()
    hour = target_hour if target_hour is not None else now.hour
    
    # Heuristic for peak hours (08:00-10:00 and 17:00-19:00)
    peak_multiplier = 1.6 if (8 <= hour <= 10 or 17 <= hour <= 20) else 1.0
    
    live_data = []
    for corridor in CORRIDORS:
        # Add some randomness (+/- 10%)
        random_factor = random.uniform(0.9, 1.1)
        volume = int(corridor["base_volume"] * peak_multiplier * random_factor)
        
        # Inversely relate speed to volume
        # max speed 60, min 5
        speed = max(5, int(70 - (volume / 15)))
        
        # Use ML model for congestion prediction
        congestion = predict_congestion(volume, speed)
            
        live_data.append({
            "id": corridor["id"],
            "name": corridor["name"],
            "coords": corridor["coords"],
            "vehicle_count": volume,
            "avg_speed": speed,
            "congestion": congestion,
            "timestamp": now.strftime("%H:%M:%S")
        })
        
    return live_data
