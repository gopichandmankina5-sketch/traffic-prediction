import pandas as pd
import numpy as np
import os
import random

# Get the script's directory and project root
script_dir = os.path.dirname(os.path.abspath(__file__))
dataset_path = os.path.join(script_dir, 'india_traffic_weather_dataset_10000.csv')

def generate_dataset(num_samples=10000):
    np.random.seed(42)
    random.seed(42)
    
    cities = ['Mumbai', 'Delhi', 'Bengaluru', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata']
    locations = ['MG Road', 'Airport Road', 'Main Highway', 'City Center', 'IT Park Intersection']
    
    data = []
    
    for _ in range(num_samples):
        city = random.choice(cities)
        location = random.choice(locations)
        
        # Time features
        hour_of_day = random.randint(0, 23)
        day_of_week = random.randint(0, 6) # 0: Monday, 6: Sunday
        
        is_rush_hour = hour_of_day in [8, 9, 10, 17, 18, 19]
        is_weekend = day_of_week >= 5
        
        # Weather generation (target)
        weather_probs = ['Clear'] * 50 + ['Cloudy'] * 30 + ['Rain'] * 15 + ['Storm'] * 5
        if 6 <= hour_of_day <= 18:
            weather_probs += ['Clear'] * 10 
        weather = random.choice(weather_probs)
        
        # Environmental features based on weather
        if weather == 'Clear':
            temp = random.randint(25, 45)
            humidity = random.randint(20, 50)
            wind_speed = random.randint(0, 15)
        elif weather == 'Cloudy':
            temp = random.randint(22, 35)
            humidity = random.randint(50, 75)
            wind_speed = random.randint(5, 20)
        elif weather == 'Rain':
            temp = random.randint(20, 30)
            humidity = random.randint(75, 95)
            wind_speed = random.randint(10, 30)
        else: # Storm
            temp = random.randint(18, 28)
            humidity = random.randint(85, 100)
            wind_speed = random.randint(30, 60)
            
        # Traffic features based on time and weather
        base_vehicle_count = random.randint(100, 500)
        if is_rush_hour and not is_weekend:
            base_vehicle_count += random.randint(300, 600)
        
        if weather == 'Storm':
            base_vehicle_count = int(base_vehicle_count * 0.5)
        elif weather == 'Rain':
            base_vehicle_count = int(base_vehicle_count * 0.8)
            
        vehicle_count = base_vehicle_count
        
        # Speed correlates with congestion/vehicle count
        if vehicle_count > 800:
            avg_speed = random.randint(10, 25)
            congestion = "High"
        elif vehicle_count > 400:
            avg_speed = random.randint(20, 45)
            congestion = "Medium"
        else:
            avg_speed = random.randint(40, 80)
            congestion = "Low"
            
        # Weather penalties on speed
        if weather == 'Storm':
            avg_speed = int(avg_speed * 0.6)
        elif weather == 'Rain':
            avg_speed = int(avg_speed * 0.8)
            
        avg_speed = max(5, avg_speed) # Minimum 5km/h
        
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        
        data.append({
            'City': city,
            'Location': location,
            'Day': day_names[day_of_week],
            'Time': f"{hour_of_day:02d}:{(random.randint(0, 59)):02d}",
            'vehicle_count': vehicle_count,
            'avg_speed': avg_speed,
            'humidity': humidity,
            'temperature': temp,
            'wind_speed': wind_speed,
            'hour_of_day': hour_of_day,
            'day_of_week': day_of_week,
            'congestion': congestion,
            'weather': weather
        })
        
    df = pd.DataFrame(data)
    df.to_csv(dataset_path, index=False)
    print(f"Dataset securely generated at: {dataset_path}")
    print(f"Total Rows: {len(df)}")
    
if __name__ == "__main__":
    generate_dataset()
