import pandas as pd
import numpy as np
import joblib
import os
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import accuracy_score, classification_report
try:
    from imblearn.over_sampling import SMOTE
except ImportError:
    SMOTE = None

# Set project root path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

# ------------------------------------------------
# STEP 1 — USE EXISTING DATASET
# ------------------------------------------------
dataset_path = os.path.join(PROJECT_ROOT, "data", "historical", "ap_tamilnadu_traffic_weather_dataset_20000.csv")

if not os.path.exists(dataset_path):
    # Fallback to current dir if absolute fails
    dataset_path = "../data/historical/ap_tamilnadu_traffic_weather_dataset_20000.csv"

print(f"Loading dataset from: {dataset_path}")
df = pd.read_csv(dataset_path)

# ------------------------------------------------
# STEP 2 — IMPROVE FEATURE PROCESSING
# ------------------------------------------------
# Derived features
df['hour_of_day'] = df['hour']

# Generate day_of_week for training as requested (0-6)
np.random.seed(42)
df['day_of_week'] = np.random.randint(0, 7, size=len(df))
df['is_weekend'] = df['day_of_week'].apply(lambda x: 1 if x >= 5 else 0)

# rain_intensity: derived from weather and humidity
def get_rain_intensity(row):
    w = str(row['weather']).lower()
    h = row['humidity']
    if 'storm' in w: return 1.0
    if 'rain' in w: return h / 100.0
    return 0.0

df['rain_intensity'] = df.apply(get_rain_intensity, axis=1)

# traffic_density_ratio = traffic_volume / road_capacity
road_capacities = {
    'highway': 2000,
    'arterial': 1500,
    'urban': 800,
    'rural': 600
}
df['traffic_density_ratio'] = df.apply(lambda x: x['traffic_volume'] / road_capacities.get(x['road_type'], 1000), axis=1)

# Add missing features mentioned in Step 4
if 'visibility' not in df.columns:
    vis_map = {'clear': 10, 'cloudy': 7, 'rain': 4, 'storm': 1, 'fog': 0.5}
    df['visibility'] = df['weather'].map(vis_map).fillna(8)
    
if 'wind_speed' not in df.columns:
    def get_wind(row):
        w = str(row['weather']).lower()
        if 'storm' in w: return 40 + np.random.randint(0, 20)
        if 'rain' in w: return 15 + np.random.randint(0, 10)
        return 5 + np.random.randint(0, 10)
    df['wind_speed'] = df.apply(get_wind, axis=1)

# ------------------------------------------------
# STEP 3 — BETTER CATEGORICAL ENCODING
# ------------------------------------------------
le_city = LabelEncoder()
df['city_enc'] = le_city.fit_transform(df['city'])

le_road = LabelEncoder()
df['road_type_enc'] = le_road.fit_transform(df['road_type'])

le_weather = LabelEncoder()
df['weather_enc'] = le_weather.fit_transform(df['weather'])

# ------------------------------------------------
# STEP 4 — DATA SCALING
# ------------------------------------------------
scaler = StandardScaler()
numeric_cols = ['temperature', 'humidity', 'traffic_volume', 'visibility', 'wind_speed', 'traffic_density_ratio', 'hour_of_day']
df_scaled = df.copy()
df_scaled[numeric_cols] = scaler.fit_transform(df[numeric_cols])

# ------------------------------------------------
# PREPARE DATA FOR MODELING
# ------------------------------------------------
# Select features
features = ['city_enc', 'road_type_enc', 'weather_enc', 'hour_of_day', 'day_of_week', 'is_weekend', 
            'rain_intensity', 'traffic_density_ratio', 'temperature', 'humidity', 
            'traffic_volume', 'visibility', 'wind_speed']

X = df_scaled[features]
y = df['congestion_level']

# ------------------------------------------------
# STEP 7 — HANDLE CLASS IMBALANCE
# ------------------------------------------------
if SMOTE:
    smote = SMOTE(random_state=42)
    X_res, y_res = smote.fit_resample(X, y)
else:
    X_res, y_res = X, y

# Split data
X_train, X_test, y_train, y_test = train_test_split(X_res, y_res, test_size=0.2, random_state=42)

# ------------------------------------------------
# STEP 5 — USE ADVANCED MODEL CONFIGURATION
# ------------------------------------------------
model = RandomForestClassifier(
    n_estimators=300,
    max_depth=20,
    min_samples_split=5,
    min_samples_leaf=2,
    random_state=42
)

model.fit(X_train, y_train)

# ------------------------------------------------
# STEP 6 — CROSS VALIDATION
# ------------------------------------------------
cv_scores = cross_val_score(model, X_res, y_res, cv=5)
cv_acc = cv_scores.mean()
print(f"Cross Validation Accuracy: {cv_acc:.4f}")

# ------------------------------------------------
# STEP 8 — FEATURE IMPORTANCE ANALYSIS
# ------------------------------------------------
importances = model.feature_importances_
importance_summary = sorted(zip(features, importances), key=lambda x: x[1], reverse=True)

print("\nFeature Importance Summary:")
for name, imp in importance_summary:
    print(f"{name}: {imp:.4f}")

# Final accuracy check
y_pred = model.predict(X_test)
final_acc = accuracy_score(y_test, y_pred)
print(f"\nFinal Test Accuracy: {final_acc:.4f}")
print("\nClassification Report:")
print(classification_report(y_test, y_pred))

# ------------------------------------------------
# STEP 9 — SAVE TRAINED MODEL
# ------------------------------------------------
# Ensure model directory is correct for dump
# Saved metadata for inference consistency
model_metadata = {
    'model': model,
    'scaler': scaler,
    'le_city': le_city,
    'le_road': le_road,
    'le_weather': le_weather,
    'feature_names': features,
    'numeric_cols': numeric_cols
}
model_file = os.path.join(BASE_DIR, "traffic_model.pkl")
joblib.dump(model_metadata, model_file)

print(f"\nModel saved to: {model_file}")