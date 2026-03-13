def score_route(distance_km, travel_time_min, congestion_level):
    """
    Calculates a route score from 0-100.
    Score = 100 - (Distance_Factor * 0.2 + Time_Factor * 0.3 + Congestion_Factor * 0.5)
    """
    # Normalize factors (clamped to sensible maximums for calculation)
    dist_factor = min(distance_km, 50) * 2  # Max 100
    time_factor = min(travel_time_min, 120) * (100/120) # Max 100
    
    congestion_map = {
        "Low": 0,
        "Medium": 40,
        "High": 80
    }
    cong_factor = congestion_map.get(congestion_level, 0)
    
    score = 100 - (dist_factor * 0.2 + time_factor * 0.3 + cong_factor * 0.5)
    return round(max(0, score), 1)

def get_congestion_multiplier(level):
    multipliers = {
        "Low": 1.0,
        "Medium": 1.35,
        "High": 1.85
    }
    return multipliers.get(level, 1.0)
