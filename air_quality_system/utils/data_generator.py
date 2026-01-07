"""
Data generation utilities for testing and training the AQI prediction system.

This module provides functions to generate synthetic sensor data and AQI values
for testing and initial model training.
"""

import random
import numpy as np
from datetime import datetime, timedelta
from typing import List, Tuple
from ..models import SensorReading


def generate_synthetic_sensor_data(
    num_samples: int = 1000,
    start_time: datetime = None,
    interval_minutes: int = 60
) -> List[SensorReading]:
    """
    Generate synthetic sensor data for testing and training.
    
    Args:
        num_samples: Number of samples to generate
        start_time: Starting timestamp (defaults to 30 days ago)
        interval_minutes: Interval between samples in minutes
        
    Returns:
        List of SensorReading objects
    """
    if start_time is None:
        start_time = datetime.now() - timedelta(days=30)
    
    readings = []
    current_time = start_time
    
    # Base values for realistic variation
    base_values = {
        'pm25': 25.0,
        'pm10': 35.0,
        'no2': 20.0,
        'so2': 10.0,
        'co': 1.0,
        'o3': 50.0,
        'temperature': 22.0,
        'humidity': 60.0,
        'wind_speed': 2.5
    }
    
    # Seasonal and daily patterns
    for i in range(num_samples):
        # Add daily pattern (higher pollution during rush hours)
        hour = current_time.hour
        daily_factor = 1.0
        if 7 <= hour <= 9 or 17 <= hour <= 19:  # Rush hours
            daily_factor = 1.3
        elif 2 <= hour <= 5:  # Early morning (lower pollution)
            daily_factor = 0.7
        
        # Add seasonal pattern (higher pollution in winter)
        month = current_time.month
        seasonal_factor = 1.0
        if month in [12, 1, 2]:  # Winter
            seasonal_factor = 1.2
        elif month in [6, 7, 8]:  # Summer
            seasonal_factor = 0.9
        
        # Generate correlated pollutant values
        pollution_factor = daily_factor * seasonal_factor
        
        # Add some random weather events
        weather_event = random.random()
        if weather_event < 0.05:  # 5% chance of high pollution event
            pollution_factor *= 2.0
        elif weather_event < 0.1:  # 5% chance of clean air event
            pollution_factor *= 0.5
        
        # Generate values with realistic correlations
        pm25 = max(0, base_values['pm25'] * pollution_factor + random.gauss(0, 5))
        pm10 = max(pm25, pm25 * 1.4 + random.gauss(0, 8))  # PM10 >= PM2.5
        no2 = max(0, base_values['no2'] * pollution_factor + random.gauss(0, 3))
        so2 = max(0, base_values['so2'] * pollution_factor + random.gauss(0, 2))
        co = max(0, base_values['co'] * pollution_factor + random.gauss(0, 0.2))
        o3 = max(0, base_values['o3'] * (2.0 - pollution_factor) + random.gauss(0, 10))  # Inverse correlation
        
        # Weather parameters
        temp = base_values['temperature'] + random.gauss(0, 5)
        humidity = max(0, min(100, base_values['humidity'] + random.gauss(0, 15)))
        wind_speed = max(0, base_values['wind_speed'] + random.gauss(0, 1))
        
        # Create sensor reading
        reading = SensorReading(
            timestamp=current_time,
            pm25=pm25,
            pm10=pm10,
            no2=no2,
            so2=so2,
            co=co,
            o3=o3,
            temperature=temp,
            humidity=humidity,
            wind_speed=wind_speed
        )
        
        readings.append(reading)
        current_time += timedelta(minutes=interval_minutes)
    
    return readings


def calculate_aqi_from_reading(reading: SensorReading) -> float:
    """
    Calculate AQI value from sensor reading using simplified EPA formula.
    
    Args:
        reading: SensorReading object
        
    Returns:
        AQI value
    """
    # Simplified AQI calculation for each pollutant
    def pm25_to_aqi(pm25):
        if pm25 <= 12.0:
            return pm25 * 50 / 12.0
        elif pm25 <= 35.4:
            return 50 + (pm25 - 12.0) * 50 / (35.4 - 12.0)
        elif pm25 <= 55.4:
            return 100 + (pm25 - 35.4) * 50 / (55.4 - 35.4)
        elif pm25 <= 150.4:
            return 150 + (pm25 - 55.4) * 50 / (150.4 - 55.4)
        elif pm25 <= 250.4:
            return 200 + (pm25 - 150.4) * 100 / (250.4 - 150.4)
        else:
            return 300 + (pm25 - 250.4) * 200 / (500.4 - 250.4)
    
    def pm10_to_aqi(pm10):
        if pm10 <= 54:
            return pm10 * 50 / 54
        elif pm10 <= 154:
            return 50 + (pm10 - 54) * 50 / (154 - 54)
        elif pm10 <= 254:
            return 100 + (pm10 - 154) * 50 / (254 - 154)
        elif pm10 <= 354:
            return 150 + (pm10 - 254) * 50 / (354 - 254)
        elif pm10 <= 424:
            return 200 + (pm10 - 354) * 100 / (424 - 354)
        else:
            return 300 + (pm10 - 424) * 200 / (604 - 424)
    
    def o3_to_aqi(o3):
        if o3 <= 54:
            return o3 * 50 / 54
        elif o3 <= 70:
            return 50 + (o3 - 54) * 50 / (70 - 54)
        elif o3 <= 85:
            return 100 + (o3 - 70) * 50 / (85 - 70)
        elif o3 <= 105:
            return 150 + (o3 - 85) * 50 / (105 - 85)
        elif o3 <= 200:
            return 200 + (o3 - 105) * 100 / (200 - 105)
        else:
            return min(500, 300 + (o3 - 200) * 200 / (400 - 200))
    
    # Calculate AQI for each pollutant
    pm25_aqi = pm25_to_aqi(reading.pm25)
    pm10_aqi = pm10_to_aqi(reading.pm10)
    o3_aqi = o3_to_aqi(reading.o3)
    
    # Simplified calculations for other pollutants
    no2_aqi = min(500, reading.no2 * 2.5)
    so2_aqi = min(500, reading.so2 * 5.0)
    co_aqi = min(500, reading.co * 50)
    
    # Return the maximum (worst) AQI
    return max(pm25_aqi, pm10_aqi, o3_aqi, no2_aqi, so2_aqi, co_aqi)


def generate_training_dataset(num_samples: int = 1000) -> Tuple[List[SensorReading], List[float]]:
    """
    Generate a complete training dataset with sensor readings and corresponding AQI values.
    
    Args:
        num_samples: Number of samples to generate
        
    Returns:
        Tuple of (sensor_readings, aqi_values)
    """
    readings = generate_synthetic_sensor_data(num_samples)
    aqi_values = [calculate_aqi_from_reading(reading) for reading in readings]
    
    return readings, aqi_values


def add_noise_to_readings(readings: List[SensorReading], noise_level: float = 0.1) -> List[SensorReading]:
    """
    Add noise to sensor readings to simulate real-world sensor variations.
    
    Args:
        readings: List of sensor readings
        noise_level: Level of noise to add (0.0 to 1.0)
        
    Returns:
        List of noisy sensor readings
    """
    noisy_readings = []
    
    for reading in readings:
        # Add proportional noise to each sensor value
        noisy_reading = SensorReading(
            timestamp=reading.timestamp,
            pm25=max(0, reading.pm25 * (1 + random.gauss(0, noise_level))),
            pm10=max(0, reading.pm10 * (1 + random.gauss(0, noise_level))),
            no2=max(0, reading.no2 * (1 + random.gauss(0, noise_level))),
            so2=max(0, reading.so2 * (1 + random.gauss(0, noise_level))),
            co=max(0, reading.co * (1 + random.gauss(0, noise_level))),
            o3=max(0, reading.o3 * (1 + random.gauss(0, noise_level))),
            temperature=reading.temperature + random.gauss(0, 2),
            humidity=max(0, min(100, reading.humidity + random.gauss(0, 5))),
            wind_speed=max(0, reading.wind_speed * (1 + random.gauss(0, noise_level))),
            sensor_status=reading.sensor_status.copy()
        )
        
        noisy_readings.append(noisy_reading)
    
    return noisy_readings