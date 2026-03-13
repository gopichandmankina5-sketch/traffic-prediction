"""
Weather API Routes
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import requests
import os
from datetime import datetime

router = APIRouter()

# Weather API (OpenWeatherMap)
OPENWEATHER_API_KEY = os.environ.get('OPENWEATHER_API_KEY', 'your_openweathermap_api_key_here')

class WeatherRequest(BaseModel):
    lat: float
    lon: float

@router.post("/weather")
async def get_weather(request: WeatherRequest):
    """
    Fetches real-time and hourly weather forecast from OpenWeatherMap.
    Params: lat, lon
    """
    try:
        current_url = f"https://api.openweathermap.org/data/2.5/weather?lat={request.lat}&lon={request.lon}&appid={OPENWEATHER_API_KEY}&units=metric"
        forecast_url = f"https://api.openweathermap.org/data/2.5/forecast?lat={request.lat}&lon={request.lon}&appid={OPENWEATHER_API_KEY}&units=metric"
        
        current_resp = requests.get(current_url, timeout=10)
        forecast_resp = requests.get(forecast_url, timeout=10)
        
        if current_resp.status_code != 200:
            # Fallback for demo if key is invalid
            return {
                "condition": "Clouds",
                "temp": 28,
                "visibility": 8,
                "rain_prob": 15,
                "humidity": 65,
                "is_fallback": True
            }

        c = current_resp.json()
        f = forecast_resp.json()
        
        # Determine rain probability from forecast (next 3 hours)
        rain_prob = 0
        if "list" in f and len(f["list"]) > 0:
            next_f = f["list"][0]
            rain_prob = int(next_f.get("pop", 0) * 100)

        return {
            "condition": c["weather"][0]["main"],
            "temp": round(c["main"]["temp"]),
            "visibility": round(c.get("visibility", 10000) / 1000),
            "rain_prob": rain_prob,
            "humidity": c["main"]["humidity"],
            "is_fallback": False
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
