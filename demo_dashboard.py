"""
Demo script for the Air Quality Dashboard.

This script demonstrates the complete web dashboard functionality.
"""

import webbrowser
import time
import requests
import json

def main():
    """Main demo function."""
    print("🌬️  Air Quality Dashboard Demo")
    print("=" * 50)
    
    dashboard_url = "http://localhost:8000"
    
    # Check if server is running
    print("🔍 Checking if dashboard server is running...")
    try:
        response = requests.get(f"{dashboard_url}/api/status", timeout=5)
        if response.status_code == 200:
            print("✅ Dashboard server is running!")
        else:
            print("❌ Dashboard server returned error:", response.status_code)
            return
    except requests.exceptions.RequestException as e:
        print("❌ Dashboard server is not running!")
        print("💡 Please start the server first:")
        print("   python -m air_quality_system.web_server --dashboard-only")
        return
    
    print("\n📊 Dashboard Features:")
    print("   • Real-time AQI monitoring with color-coded display")
    print("   • Interactive charts showing air quality trends")
    print("   • Sensor status indicators with live updates")
    print("   • Manual control action buttons")
    print("   • System health and performance monitoring")
    print("   • Responsive design for mobile and desktop")
    print("   • WebSocket connections for live updates")
    
    print("\n🔗 API Endpoints Available:")
    endpoints = [
        "/api/status - System status and health",
        "/api/current-aqi - Current air quality reading",
        "/api/sensors - Sensor status and connectivity",
        "/api/predictions - Historical predictions",
        "/api/control-actions - Recent control actions",
        "/api/historical-data - Historical sensor data",
        "/api/system-report - Comprehensive system report"
    ]
    
    for endpoint in endpoints:
        print(f"   • {endpoint}")
    
    print(f"\n🌐 Opening dashboard in your browser...")
    print(f"   URL: {dashboard_url}")
    
    # Open the dashboard in the default browser
    try:
        webbrowser.open(dashboard_url)
        print("✅ Dashboard opened in browser!")
    except Exception as e:
        print(f"❌ Could not open browser: {e}")
        print(f"💡 Please manually open: {dashboard_url}")
    
    print("\n🎮 Dashboard Usage:")
    print("   1. View real-time AQI on the main display")
    print("   2. Check sensor status in the sensor panel")
    print("   3. Use control buttons to trigger actions")
    print("   4. Monitor system statistics and health")
    print("   5. View charts for historical trends")
    
    print("\n🔧 Technical Details:")
    print("   • Backend: FastAPI with WebSocket support")
    print("   • Frontend: Bootstrap 5 with Chart.js")
    print("   • Database: SQLite with real-time updates")
    print("   • Architecture: RESTful API + WebSocket")
    
    print("\n" + "=" * 50)
    print("🎉 Demo complete! The dashboard is now ready to use.")
    print("📱 Access it anytime at: http://localhost:8000")

if __name__ == "__main__":
    main()