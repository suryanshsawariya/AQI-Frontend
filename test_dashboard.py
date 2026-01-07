"""
Test script to demonstrate the Air Quality Dashboard functionality.
"""

import requests
import json
import time
from datetime import datetime

def test_dashboard_api():
    """Test the dashboard API endpoints."""
    base_url = "http://localhost:8000"
    
    print("🧪 Testing Air Quality Dashboard API...")
    print("=" * 50)
    
    # Test system status
    print("\n📊 Testing System Status:")
    try:
        response = requests.get(f"{base_url}/api/status")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ System Status: {data['success']}")
            print(f"   Running: {data['data']['running']}")
            print(f"   Edge Mode: {data['data']['edge_mode']}")
            print(f"   Timestamp: {data['data']['timestamp']}")
        else:
            print(f"❌ Status check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing status: {e}")
    
    # Test current AQI
    print("\n🌬️ Testing Current AQI:")
    try:
        response = requests.get(f"{base_url}/api/current-aqi")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ AQI API: {data['success']}")
            if data['data']['prediction']:
                pred = data['data']['prediction']
                print(f"   AQI Value: {pred['aqi_value']}")
                print(f"   Category: {pred['aqi_category']}")
                print(f"   Confidence: {pred['confidence']:.2%}")
        else:
            print(f"❌ AQI check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing AQI: {e}")
    
    # Test sensor status
    print("\n🔧 Testing Sensor Status:")
    try:
        response = requests.get(f"{base_url}/api/sensors")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Sensors API: {data['success']}")
            print(f"   Sensors detected: {len(data['data'])}")
            for sensor_id, sensor_info in data['data'].items():
                print(f"   - {sensor_id}: {sensor_info['status']}")
        else:
            print(f"❌ Sensors check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing sensors: {e}")
    
    # Test predictions
    print("\n📈 Testing Predictions:")
    try:
        response = requests.get(f"{base_url}/api/predictions?hours=1")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Predictions API: {data['success']}")
            print(f"   Recent predictions: {len(data['data'])}")
        else:
            print(f"❌ Predictions check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing predictions: {e}")
    
    # Test control actions
    print("\n🎛️ Testing Control Actions:")
    try:
        response = requests.get(f"{base_url}/api/control-actions?hours=1")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Control Actions API: {data['success']}")
            print(f"   Recent actions: {len(data['data'])}")
        else:
            print(f"❌ Control actions check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing control actions: {e}")
    
    # Test manual control action
    print("\n🚀 Testing Manual Control Action:")
    try:
        action_data = {
            "device_id": "test_device",
            "action_type": "activate",
            "parameters": {"intensity": "high"},
            "priority": 1
        }
        response = requests.post(f"{base_url}/api/control-action", json=action_data)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Manual Action: {data['success']}")
            print(f"   Message: {data['message']}")
        else:
            print(f"❌ Manual action failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing manual action: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Dashboard API Testing Complete!")
    print(f"🌐 Access the dashboard at: {base_url}")
    print("📱 The dashboard includes:")
    print("   • Real-time AQI display with color coding")
    print("   • Interactive charts and graphs")
    print("   • Sensor status monitoring")
    print("   • Manual control action buttons")
    print("   • System health and statistics")
    print("   • Live WebSocket updates")

if __name__ == "__main__":
    test_dashboard_api()