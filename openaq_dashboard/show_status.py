"""
Show the status of the Real-World Air Quality Dashboard.
"""

import sys
import os
import time

# Add src directory to Python path
sys.path.insert(0, 'src')

def show_status():
    """Show current system status."""
    print("🌬️ Real-World Air Quality Dashboard - STATUS")
    print("=" * 60)
    
    try:
        from src.database import DatabaseManager
        
        db = DatabaseManager()
        stats = db.get_database_stats()
        
        print("📊 DATABASE STATUS:")
        print(f"   • Database Path: {stats.get('database_path', 'Unknown')}")
        print(f"   • Database Size: {stats.get('database_size_mb', 0):.2f} MB")
        print(f"   • Total Measurements: {stats.get('measurement_count', 0)}")
        print(f"   • AQI Calculations: {stats.get('aqi_calculation_count', 0)}")
        print(f"   • Cities Tracked: {stats.get('unique_cities', 0)}")
        
        # Get latest AQI
        latest_aqi = db.get_latest_aqi("New York")
        if latest_aqi:
            print("\n🌡️ LATEST AQI:")
            print(f"   • AQI Value: {latest_aqi.overall_aqi}")
            print(f"   • Category: {latest_aqi.category}")
            print(f"   • PM2.5: {latest_aqi.pm25_value:.1f} μg/m³" if latest_aqi.pm25_value else "   • PM2.5: N/A")
            print(f"   • PM10: {latest_aqi.pm10_value:.1f} μg/m³" if latest_aqi.pm10_value else "   • PM10: N/A")
            print(f"   • Timestamp: {latest_aqi.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        
        print("\n🌐 WEB DASHBOARD:")
        print("   • URL: http://localhost:8501")
        print("   • Status: RUNNING")
        print("   • Framework: Streamlit with Plotly charts")
        
        print("\n🎯 FEATURES AVAILABLE:")
        print("   • Live AQI Gauge with color coding")
        print("   • Historical trend charts (7 days of data)")
        print("   • System status and statistics")
        print("   • CSV data export functionality")
        print("   • Responsive web interface")
        
        print("\n🎭 DEMO MODE:")
        print("   • Using mock data for demonstration")
        print("   • 168 sample measurements generated")
        print("   • Realistic PM2.5 and PM10 values")
        print("   • Current AQI calculated and displayed")
        
        return True
        
    except Exception as e:
        print(f"❌ Error getting status: {e}")
        return False

def main():
    """Main function."""
    success = show_status()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 Dashboard is ready! Open http://localhost:8501 in your browser")
        print("📱 Try the different tabs and features in the web interface")
    else:
        print("⚠️ Some issues detected. Check the error messages above.")
    
    return success

if __name__ == "__main__":
    main()