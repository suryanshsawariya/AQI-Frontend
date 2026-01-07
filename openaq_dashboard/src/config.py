"""
Configuration settings for the OpenAQ Air Quality Dashboard.
"""

import os
from datetime import timedelta

# API Configuration
OPENAQ_BASE_URL = "https://api.openaq.org/v2"
API_TIMEOUT = 30  # seconds
RETRY_ATTEMPTS = 3
RETRY_DELAY = 5  # seconds

# Data Collection Settings
FETCH_INTERVAL_MINUTES = 15
HISTORICAL_YEARS = 5
BATCH_SIZE = 1000  # Records per API request

# Default city (can be changed in GUI)
DEFAULT_CITY = "New York"
DEFAULT_COUNTRY = "US"

# Database Configuration
DATABASE_PATH = "data/air_quality.db"
CSV_EXPORT_PATH = "exports/air_quality_data.csv"

# Supported Parameters
SUPPORTED_PARAMETERS = ["pm25", "pm10", "no2", "so2", "o3", "co"]
PRIMARY_PARAMETERS = ["pm25", "pm10"]  # Focus parameters for the dashboard

# AQI Calculation Breakpoints (US EPA Standard)
AQI_BREAKPOINTS = {
    "pm25": [
        (0, 12.0, 0, 50),      # Good
        (12.1, 35.4, 51, 100), # Moderate
        (35.5, 55.4, 101, 150), # Unhealthy for Sensitive Groups
        (55.5, 150.4, 151, 200), # Unhealthy
        (150.5, 250.4, 201, 300), # Very Unhealthy
        (250.5, 350.4, 301, 400), # Hazardous
        (350.5, 500.4, 401, 500)  # Hazardous
    ],
    "pm10": [
        (0, 54, 0, 50),
        (55, 154, 51, 100),
        (155, 254, 101, 150),
        (255, 354, 151, 200),
        (355, 424, 201, 300),
        (425, 504, 301, 400),
        (505, 604, 401, 500)
    ]
}

# AQI Categories
AQI_CATEGORIES = {
    (0, 50): {"category": "Good", "color": "#00E400", "description": "Air quality is satisfactory"},
    (51, 100): {"category": "Moderate", "color": "#FFFF00", "description": "Air quality is acceptable"},
    (101, 150): {"category": "Unhealthy for Sensitive Groups", "color": "#FF7E00", "description": "Sensitive individuals may experience health effects"},
    (151, 200): {"category": "Unhealthy", "color": "#FF0000", "description": "Everyone may experience health effects"},
    (201, 300): {"category": "Very Unhealthy", "color": "#8F3F97", "description": "Health alert: everyone may experience serious health effects"},
    (301, 500): {"category": "Hazardous", "color": "#7E0023", "description": "Health warnings of emergency conditions"}
}

# GUI Configuration
WINDOW_TITLE = "Real-World Air Quality Dashboard"
WINDOW_SIZE = (1200, 800)
REFRESH_INTERVAL_SECONDS = 900  # 15 minutes

# Logging Configuration
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_FILE = "data/air_quality.log"