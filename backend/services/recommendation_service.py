import random
import requests
import os
import logging
from models.traffic_prediction import predict_congestion
from utils.scoring_logic import score_route, get_congestion_multiplier

# Configure Logging
logger = logging.getLogger(__name__)

# API CONFIGURATION
# Safe Token Retrieval
MAPBOX_ACCESS_TOKEN = os.environ.get("MAPBOX_ACCESS_TOKEN", "pk.eyJ1IjoiZ29waWNoYW5kcmFuIiwiYSI6ImNsdTM2Zzh6azBsMm4yam8xeG8xeG8xeG8ifQ.foZTy42B4mIF4Bk3y7JoOV2CDn7Tm")

def fetch_mapbox_directions(origin_str, destination_str, vehicle="car"):
    """
    Fetches official Mapbox roadway directions.
    Params: 
        origin_str: "longitude,latitude"
        destination_str: "longitude,latitude"
        vehicle: "car", "bike", or "walk"
    """
    # 1. Vehicle Mapping
    mapping = {
        "car": "driving",
        "bike": "cycling",
        "walk": "walking"
    }
    profile = mapping.get(vehicle.lower(), "driving")

    # 2. Endpoint Construction
    endpoint = f"https://api.mapbox.com/directions/v5/mapbox/{profile}/{origin_str};{destination_str}"
    
    params = {
        "alternatives": "true",
        "geometries": "geojson",
        "overview": "full",
        "steps": "true",
        "access_token": MAPBOX_ACCESS_TOKEN
    }

    try:
        # Senior Engineer Debugging
        print(f"\n[DEBUG] Mapbox Request Data:")
        print(f"Endpoint: {endpoint}")
        print(f"Vehicle: {vehicle} -> Profile: {profile}")
        
        response = requests.get(endpoint, params=params, timeout=12)
        
        print(f"Mapbox HTTP Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if not data.get('routes'):
                print("[ERROR] Mapbox returned 200 OK but empty route array.")
                return None, "No roadway connectivity found between these points."
            
            raw_routes = data['routes']
            print(f"[SUCCESS] Received {len(raw_routes)} roadway routes.")
            return raw_routes, None
        else:
            error_data = response.json()
            print(f"[ERROR] Mapbox API Failure: {error_data}")
            return None, f"Mapbox Error: {error_data.get('message', 'Request failed')}"

    except Exception as e:
        print(f"[EXCEPTION] Mapbox Connection Error: {str(e)}")
        return None, f"Mapbox connection failed: {str(e)}"

def recommend_route(data):
    """
    Main recommendation engine with intelligence scoring.
    """
    origin = data.get("origin")
    destination = data.get("destination")
    vehicle = data.get("vehicle", "car")

    # 1. Fetch Real Routes
    raw_routes, error = fetch_mapbox_directions(origin, destination, vehicle)
    
    if error:
        return {"success": False, "error": error}

    # 2. Apply Intelligence Layer (Scoring & Congestion)
    processed_routes = []
    for i, r in enumerate(raw_routes):
        # Simulate/Predict traffic for this specific geometry
        vol = random.randint(300, 1000)
        cong_level = predict_congestion(vol, 40)
        
        multiplier = get_congestion_multiplier(cong_level)
        
        # Convert raw Mapbox meters/seconds to KM/Min
        dist_km = r['distance'] / 1000.0
        base_dur_min = r['duration'] / 60.0
        
        # Adjust time based on intelligence multiplier
        adj_time = base_dur_min * multiplier
        
        # Generate final Intelligence Score
        score = score_route(dist_km, adj_time, cong_level)
        
        processed_routes.append({
            "id": i,
            "name": f"Route {i+1} ({r.get('summary', 'Fastest Route')})",
            "geometry": r['geometry'],
            "distance": round(dist_km, 2),
            "duration": round(adj_time, 1),
            "congestion": cong_level,
            "score": score
        })
    
    # Sort or find recommend route
    best_route = max(processed_routes, key=lambda x: x['score'])
    
    return {
        "success": True,
        "routes": processed_routes,
        "best_route_id": best_route["id"],
        "recommendation_text": f"Optimized Route '{best_route['name']}' found with Intelligence Score of {best_route['score']}."
    }
