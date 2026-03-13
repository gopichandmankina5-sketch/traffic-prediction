import csv
import os
from datetime import datetime
from models.traffic_prediction import predict_traffic_and_weather

# Path to historical data
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
HISTORICAL_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "historical", "historical_traffic.csv")

# Global cache for historical data to avoid repeated disk I/O
_HISTORICAL_CACHE = None

def _load_historical_data():
    """Lazy-loads historical data into memory."""
    global _HISTORICAL_CACHE
    if _HISTORICAL_CACHE is not None:
        return _HISTORICAL_CACHE
    
    _HISTORICAL_CACHE = []
    try:
        if os.path.exists(HISTORICAL_DATA_PATH):
            with open(HISTORICAL_DATA_PATH, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    _HISTORICAL_CACHE.append(row)
    except Exception as e:
        print(f"Error loading historical data into cache: {e}")
    return _HISTORICAL_CACHE

def get_historical_stats(location, day, time_str):
    """
    Retrieves historical average volume and speed from memory cache.
    """
    total_volume = 0
    total_speed = 0
    count = 0
    
    data = _load_historical_data()
    for row in data:
        if row['location'] == location and row['day'] == day and row['time'] == time_str:
            total_volume += int(row['vehicle_count'])
            total_speed += float(row['avg_speed'])
            count += 1
        
    if count > 0:
        return {
            "avg_volume": total_volume / count,
            "avg_speed": total_speed / count
        }
    return None

def predict_traffic(data):
    location = data.get("location", "Unknown")
    day = data.get("day", "Monday")
    time_str = data.get("time", "12:00")
    weather = data.get("weather", "clear").lower()
    
    current_volume = int(data.get("vehicle_count", 0))
    current_speed = float(data.get("avg_speed", 0))

    # WEATHER PENALTY FACTORS
    # Rain (-15% speed), Fog (-30% speed), Heat (-5% speed), Storm (-45% speed)
    weather_multipliers = {
        "clear": 1.0,
        "rain": 0.85,
        "fog": 0.70,
        "heat": 0.95,
        "storm": 0.55
    }
    penalty = weather_multipliers.get(weather, 1.0)

    # Fetch historical data
    hist_stats = get_historical_stats(location, day, time_str)
    
    if hist_stats:
        logical_volume = (hist_stats["avg_volume"] * 0.4) + (current_volume * 0.6)
        logical_speed = ((hist_stats["avg_speed"] * 0.4) + (current_speed * 0.6)) * penalty
    else:
        logical_volume = current_volume
        logical_speed = current_speed * penalty

    # Environmental features (derived from weather input if available)
    humidity = 0
    temperature = 0
    wind_speed = 0
    
    if weather == "rain":
        humidity = 85
        temperature = 22
        wind_speed = 15
    elif weather == "storm":
        humidity = 95
        temperature = 20
        wind_speed = 40
    elif weather == "fog":
        humidity = 90
        temperature = 18
        wind_speed = 5
    else: # clear/heat
        humidity = 40
        temperature = 35
        wind_speed = 10

    # Extract time features
    try:
        hour_val = int(time_str.split(":")[0])
    except:
        hour_val = datetime.now().hour
        
    days_map = {"Monday":0, "Tuesday":1, "Wednesday":2, "Thursday":3, "Friday":4, "Saturday":5, "Sunday":6}
    day_idx = days_map.get(day, 0)

    # ML Prediction
    ml_result = predict_traffic_and_weather(
        int(logical_volume), 
        logical_speed,
        humidity=humidity,
        temperature=temperature,
        wind_speed=wind_speed,
        hour_of_day=hour_val,
        day_of_week=day_idx
    )

    congestion = ml_result["congestion"]
    # Mapping to User-Targeted UI Labels: Optimal / Moderate / Heavy
    ui_congestion = "Optimal"
    if congestion == "High":
        ui_congestion = "Heavy"
    elif congestion == "Medium":
        ui_congestion = "Moderate"
    
    predicted_weather = ml_result["weather"]
    confidence = ml_result["confidence_score"]

    # CALCULATE AI CONGESTION SCORE (0-100)
    # Mapping: High (70-98), Medium (40-69), Low (5-39)
    if ui_congestion == "Heavy":
        score = 70 + (int(logical_volume) % 25)
    elif ui_congestion == "Moderate":
        score = 40 + (int(logical_volume) % 25)
    else: # Optimal
        score = 5 + (int(logical_volume) % 25)

    # Dynamic Risk Assessment
    risk_data = calculate_accident_risk(location, predicted_weather.lower(), logical_volume, time_str, travel_mode=data.get("vehicle", "driving"))

    return {
        "location": location,
        "day": day,
        "time": time_str,
        "weather": predicted_weather,
        "vehicle_count": current_volume,
        "avg_speed": round(logical_speed, 1),
        "historical_avg_volume": round(hist_stats["avg_volume"], 1) if hist_stats else None,
        "congestion": ui_congestion,
        "congestion_score": score,
        "confidence_score": confidence,
        "accident_probability": risk_data["probability"],
        "accident_risk_level": risk_data["level"],
        "hazard_advisory": risk_data["advisory"],
        "speed_suggestion": risk_data["speed_suggestion"],
        "weather_prediction": predicted_weather,
        "prediction_basis": "Multi-Output AI (Traffic + Weather)"
    }

def calculate_accident_risk(location, weather, volume, time_str, lat=None, lon=None, travel_mode='driving'):
    """
    CORE HAZARD INFERENCE ENGINE (Enhanced for Multi-Mode)
    Calculates dynamic risk and provides speed advisories.
    """
    risk = 0.05 if travel_mode != 'driving' else 0.1  # Baseline
    
    # 1. Weather Impact
    weather_impact = {"clear": 0.0, "rain": 0.25, "fog": 0.40, "heat": 0.10, "storm": 0.65}
    risk += weather_impact.get(weather, 0.0)
    
    # 2. Volume/Mode Interaction
    # Pedestrians & Cyclists are at higher risk in high-volume traffic
    if volume > 300:
        risk += 0.3 if travel_mode != 'driving' else 0.2
    
    # 3. Peak Hour Impact
    hour = int(time_str.split(":")[0])
    if (8 <= hour <= 10) or (17 <= hour <= 19):
        risk += 0.15
    
    # 4. Proximity-Based Hotspot Detection
    HOTSPOT_REGISTRY = [
        {"name": "Airport Junction", "lat": 17.1030, "lon": 81.8211, "desc": "Extreme Traffic Convergence"},
        {"name": "Bridge Entry", "lat": 17.0094, "lon": 81.7288, "desc": "Narrow Passage Hazard"},
        {"name": "Main Crossroads", "lat": 17.0500, "lon": 81.7500, "desc": "Blind Spot Alert"}
    ]
    
    hazard_type = "Normal Route Safety"
    detected_place = "Road Segment"
    
    # Check coordinate proximity
    if lat and lon:
        for hotspot in HOTSPOT_REGISTRY:
            dist = ((float(lat) - hotspot["lat"])**2 + (float(lon) - hotspot["lon"])**2)**0.5
            if dist < 0.01: # Approx 1km radius
                risk += 0.4 if travel_mode != 'driving' else 0.35
                hazard_type = hotspot["desc"]
                detected_place = hotspot["name"]
                break

    # 5. Speed Suggestion Logic
    # Risk-to-deceleration mapping
    if risk > 0.7:
        speed_advice = "Reduce speed by 40% (Extreme Risk)"
    elif risk > 0.4:
        speed_advice = "Reduce speed by 20% (Moderate Risk)"
    else:
        speed_advice = "Maintain cautious speed"

    if weather == "storm" and risk < 0.8: hazard_type = "Severe Environmental Hazard"
    elif (weather == "rain" or weather == "fog") and risk < 0.6: hazard_type = "Slippery Surface Warning"

    risk = min(0.98, risk)
    level = "High" if risk > 0.7 else ("Medium" if risk > 0.4 else "Low")
    
    return {
        "probability": round(risk * 100, 1),
        "level": level,
        "advisory": hazard_type,
        "place": detected_place,
        "speed_suggestion": speed_advice
    }

def predict_route_hazards(path, weather, time_str, volume, travel_mode='driving'):
    """
    SEGMENTED PATH ANALYSIS
    Scans internal route waypoints for localized risk spikes per travel mode.
    """
    hazards = []
    # Analysis intervals
    for i in range(0, len(path), 5):
        coord = path[i]
        risk_data = calculate_accident_risk("Path Segment", weather, volume, time_str, lat=coord[0], lon=coord[1], travel_mode=travel_mode)
        
        if risk_data["level"] != "Low":
            hazards.append({
                "coords": coord,
                "probability": risk_data["probability"],
                "level": risk_data["level"],
                "advisory": risk_data["advisory"],
                "place": risk_data["place"],
                "speed_suggestion": risk_data["speed_suggestion"]
            })
            
    return hazards
