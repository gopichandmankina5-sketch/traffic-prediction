from flask import Flask, render_template, request, jsonify
import json
import requests
import csv
import os
from datetime import datetime
from dotenv import load_dotenv
from services.prediction_service import predict_traffic
from services.recommendation_service import recommend_route
from services.live_data_service import get_current_traffic

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

# Google Maps API Key
GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY', '')

# Weather API (OpenWeatherMap)
OPENWEATHER_API_KEY = os.environ.get('OPENWEATHER_API_KEY', 'your_openweathermap_api_key_here')

# Set up base directory for robust pathing
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

app = Flask(
    __name__,
    template_folder=os.path.join(PROJECT_ROOT, "frontend/templates"),
    static_folder=os.path.join(PROJECT_ROOT, "frontend/static")
)

# Ensure output directory exists at the project root
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

LOG_FILE = os.path.join(OUTPUT_DIR, "logs.txt")
DATA_FILE = os.path.join(OUTPUT_DIR, "predicted_results.csv")

def log_event(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding='utf-8') as f:
        f.write(f"[{timestamp}] {message}\n")

@app.route("/")
def index():
    """Primary entry point: Direct Google Maps Interface"""
    log_event("Accessed Main Maps Interface")
    return render_template("gmaps.html", google_maps_key=GOOGLE_MAPS_API_KEY)

@app.route("/api/predict", methods=["POST"])
def api_predict():
    data = request.get_json()
    result = predict_traffic(data)
    
    # Write to CSV
    file_exists = os.path.isfile(DATA_FILE)
    with open(DATA_FILE, "a", newline="", encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["timestamp", "location", "day", "time", "vehicle_count", "avg_speed", "congestion"])
        if not file_exists:
            writer.writeheader()
        
        row = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "location": data.get("location", "Unknown"),
            "day": data.get("day", "Unknown"),
            "time": data.get("time", "Unknown"),
            "vehicle_count": result.get("vehicle_count", 0),
            "avg_speed": result.get("avg_speed", 0),
            "congestion": result.get("congestion", "Low")
        }
        writer.writerow(row)
    
    log_event(f"Prediction generated for {row['location']}")
    return jsonify(result)

@app.route("/api/live-traffic")
def api_live_traffic():
    hour = request.args.get('hour', type=int)
    data = get_current_traffic(target_hour=hour)
    log_event(f"Live traffic data requested for hour {hour if hour is not None else 'current'}")
    return jsonify(data)

@app.route("/api/weather", methods=["POST"])
def api_weather():
    """
    Fetches real-time and hourly weather forecast from OpenWeatherMap.
    Params: lat, lon
    """
    try:
        data = request.get_json()
        lat = data.get("lat")
        lon = data.get("lon")
        
        if not lat or not lon:
            return jsonify({"error": "Latitude and longitude required"}), 400
            
        current_url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={OPENWEATHER_API_KEY}&units=metric"
        forecast_url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={OPENWEATHER_API_KEY}&units=metric"
        
        current_resp = requests.get(current_url, timeout=10)
        forecast_resp = requests.get(forecast_url, timeout=10)
        
        if current_resp.status_code != 200:
            # Fallback for demo if key is invalid
            return jsonify({
                "condition": "Clear",
                "temp": 25,
                "visibility": 10,
                "rain_prob": 0,
                "humidity": 45,
                "is_fallback": True
            })

        c = current_resp.json()
        f = forecast_resp.json()
        
        # Determine rain probability from forecast (next 3 hours)
        rain_prob = 0
        if "list" in f and len(f["list"]) > 0:
            next_f = f["list"][0]
            rain_prob = int(next_f.get("pop", 0) * 100)

        return jsonify({
            "condition": c["weather"][0]["main"],
            "temp": round(c["main"]["temp"]),
            "visibility": round(c.get("visibility", 10000) / 1000),
            "rain_prob": rain_prob,
            "humidity": c["main"]["humidity"],
            "is_fallback": False
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/route", methods=["POST"])
def api_route():
    try:
        data = request.get_json()
        result = recommend_route(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/route_hazards", methods=["POST"])
def api_route_hazards():
    try:
        data = request.get_json()
        from services.prediction_service import predict_route_hazards
        hazards = predict_route_hazards(
            data.get("path", []),
            data.get("weather", "clear"),
            data.get("time", "12:00"),
            data.get("volume", 300),
            travel_mode=data.get("travel_mode", "driving")
        )
        return jsonify({"hazards": hazards})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/signal_optimize", methods=["POST"])
def api_signal_optimize():
    try:
        data = request.get_json()
        result = predict_traffic(data)
        congestion = result.get("congestion", "Low")
        
        if congestion == "High":
            green, red = 30, 60
        elif congestion == "Medium":
            green, red = 45, 45
        else:
            green, red = 60, 30
            
        return jsonify({
            "location": data.get("location", "Main Junction"),
            "predicted_congestion": congestion,
            "recommended_cycle": {
                "green": green,
                "yellow": 5,
                "red": red
            }
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)
