#!/usr/bin/env python3
"""
Launch script for the Real-World Air Quality Dashboard.
Run this from the openaq_dashboard directory.
"""

import sys
import os
import subprocess
from pathlib import Path

def main():
    """Main entry point for launching the dashboard."""
    
    # Get the directory where this script is located
    script_dir = Path(__file__).parent.absolute()
    
    # Add src directory to Python path
    src_dir = script_dir / "src"
    sys.path.insert(0, str(src_dir))
    
    # Change to src directory for proper imports
    os.chdir(src_dir)
    
    print("🌬️ Real-World Air Quality Dashboard")
    print("=" * 50)
    print("🎭 Creating demo data and starting dashboard...")
    print("📊 Dashboard will be available at: http://localhost:8502")
    print("🔧 Use Ctrl+C to stop the application")
    print("=" * 50)
    
    try:
        # First create demo data
        from database import DatabaseManager
        from aqi_calculator import AQICalculator
        from models import AirQualityMeasurement, AQICalculation
        from datetime import datetime, timedelta
        import random
        
        print("🎭 Creating demo data...")
        
        db = DatabaseManager()
        calculator = AQICalculator()
        
        # Generate demo measurements for the past 30 days
        measurements = []
        base_time = datetime.now() - timedelta(days=30)
        
        for day in range(30):
            for hour in range(0, 24, 3):  # Every 3 hours
                timestamp = base_time + timedelta(days=day, hours=hour)
                
                # Generate realistic PM2.5 and PM10 values
                pm25_base = 25 + random.gauss(0, 10)  # Base around 25 μg/m³
                pm10_base = 40 + random.gauss(0, 15)  # Base around 40 μg/m³
                
                # Add some seasonal variation
                seasonal_factor = 1 + 0.3 * (day / 30)  # Slight increase over time
                
                pm25_value = max(5, pm25_base * seasonal_factor)
                pm10_value = max(10, pm10_base * seasonal_factor)
                
                # Create measurements
                measurements.extend([
                    AirQualityMeasurement(
                        location_id=1001,
                        location_name="Demo Station NYC",
                        city="New York",
                        country="US",
                        parameter="pm25",
                        value=pm25_value,
                        unit="μg/m³",
                        timestamp=timestamp,
                        coordinates={"latitude": 40.7128, "longitude": -74.0060},
                        source_name="Demo Data"
                    ),
                    AirQualityMeasurement(
                        location_id=1001,
                        location_name="Demo Station NYC",
                        city="New York",
                        country="US",
                        parameter="pm10",
                        value=pm10_value,
                        unit="μg/m³",
                        timestamp=timestamp,
                        coordinates={"latitude": 40.7128, "longitude": -74.0060},
                        source_name="Demo Data"
                    )
                ])
        
        # Store measurements
        stored_count = db.store_measurements(measurements)
        print(f"✅ Created {stored_count} demo measurements")
        
        # Calculate and store AQI values
        aqi_count = 0
        for day in range(30):
            for hour in range(0, 24, 6):  # Every 6 hours
                timestamp = base_time + timedelta(days=day, hours=hour)
                
                # Get measurements for this time
                day_measurements = [
                    m for m in measurements 
                    if abs((m.timestamp - timestamp).total_seconds()) < 3600  # Within 1 hour
                ]
                
                if day_measurements:
                    aqi_calc = calculator.calculate_aqi_from_measurements(
                        day_measurements, "New York", timestamp
                    )
                    
                    if aqi_calc and db.store_aqi_calculation(aqi_calc):
                        aqi_count += 1
        
        print(f"✅ Created {aqi_count} demo AQI calculations")
        
        # Create current "live" data
        current_time = datetime.now()
        current_pm25 = 35 + random.gauss(0, 5)
        current_pm10 = 50 + random.gauss(0, 8)
        
        current_measurements = [
            AirQualityMeasurement(
                location_id=1001,
                location_name="Demo Station NYC",
                city="New York",
                country="US",
                parameter="pm25",
                value=current_pm25,
                unit="μg/m³",
                timestamp=current_time,
                coordinates={"latitude": 40.7128, "longitude": -74.0060},
                source_name="Demo Data"
            ),
            AirQualityMeasurement(
                location_id=1001,
                location_name="Demo Station NYC",
                city="New York",
                country="US",
                parameter="pm10",
                value=current_pm10,
                unit="μg/m³",
                timestamp=current_time,
                coordinates={"latitude": 40.7128, "longitude": -74.0060},
                source_name="Demo Data"
            )
        ]
        
        db.store_measurements(current_measurements)
        
        current_aqi = calculator.calculate_aqi_from_measurements(
            current_measurements, "New York", current_time
        )
        
        if current_aqi:
            db.store_aqi_calculation(current_aqi)
            print(f"✅ Created current AQI: {current_aqi.overall_aqi} ({current_aqi.category})")
        
        print("🚀 Starting Streamlit dashboard...")
        
        # Run Streamlit
        cmd = [sys.executable, '-m', 'streamlit', 'run', 'streamlit_app.py', '--server.port=8502']
        subprocess.run(cmd)
        
    except KeyboardInterrupt:
        print("\n👋 Dashboard stopped by user")
    except Exception as e:
        print(f"❌ Error starting dashboard: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()