import pandas as pd

def load_historical_data():
    return pd.read_csv("data/historical/historical_traffic.csv")

def load_current_data():
    return pd.read_csv("data/current/current_traffic.csv")
