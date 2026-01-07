"""
Quick test script for the Real-World Air Quality Dashboard.
"""

import sys
import os

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_imports():
    """Test that all modules can be imported."""
    print("🧪 Testing module imports...")
    
    try:
        from src.config import DEFAULT_CITY, OPENAQ_BASE_URL
        print("✅ Config module imported successfully")
        
        from src.models import AirQualityMeasurement, AQICalculation
        print("✅ Models module imported successfully")
        
        from src.openaq_client import OpenAQClient
        print("✅ OpenAQ client imported successfully")
        
        from src.database import DatabaseManager
        print("✅ Database manager imported successfully")
        
        from src.aqi_calculator import AQICalculator
        print("✅ AQI calculator imported successfully")
        
        from src.data_collector import DataCollector
        print("✅ Data collector imported successfully")
        
        print("✅ All core modules imported successfully!")
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False

def test_api_connection():
    """Test connection to OpenAQ API."""
    print("\n🌐 Testing OpenAQ API connection...")
    
    try:
        from src.openaq_client import OpenAQClient
        
        client = OpenAQClient()
        success, message = client.test_connection()
        
        if success:
            print(f"✅ {message}")
            
            # Test getting available cities
            cities = client.get_available_cities(limit=5)
            if cities:
                print(f"✅ Found {len(cities)} cities: {', '.join(cities[:3])}...")
            else:
                print("⚠️ No cities found, but connection is working")
                
            return True
        else:
            print(f"❌ {message}")
            return False
            
    except Exception as e:
        print(f"❌ API test failed: {e}")
        return False

def test_database():
    """Test database operations."""
    print("\n💾 Testing database operations...")
    
    try:
        from src.database import DatabaseManager
        
        db = DatabaseManager()
        stats = db.get_database_stats()
        
        print(f"✅ Database initialized at: {stats.get('database_path', 'Unknown')}")
        print(f"✅ Database size: {stats.get('database_size_mb', 0):.2f} MB")
        print(f"✅ Measurements: {stats.get('measurement_count', 0)}")
        print(f"✅ AQI calculations: {stats.get('aqi_calculation_count', 0)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False

def test_aqi_calculator():
    """Test AQI calculations."""
    print("\n🧮 Testing AQI calculator...")
    
    try:
        from src.aqi_calculator import AQICalculator
        
        calculator = AQICalculator()
        
        # Test PM2.5 calculation
        pm25_aqi = calculator.calculate_parameter_aqi('pm25', 35.0)
        print(f"✅ PM2.5 (35.0 μg/m³) = AQI {pm25_aqi}")
        
        # Test PM10 calculation
        pm10_aqi = calculator.calculate_parameter_aqi('pm10', 55.0)
        print(f"✅ PM10 (55.0 μg/m³) = AQI {pm10_aqi}")
        
        # Test AQI from values
        aqi_calc = calculator.calculate_aqi_from_values(pm25=35.0, pm10=55.0, city="Test City")
        if aqi_calc:
            print(f"✅ Combined AQI: {aqi_calc.overall_aqi} ({aqi_calc.category})")
        
        return True
        
    except Exception as e:
        print(f"❌ AQI calculator test failed: {e}")
        return False

def test_data_collector():
    """Test data collector initialization."""
    print("\n🔄 Testing data collector...")
    
    try:
        from src.data_collector import DataCollector
        
        collector = DataCollector("New York", "US")
        status = collector.get_status()
        
        print(f"✅ Data collector initialized for {status['city']}, {status['country']}")
        print(f"✅ Collection status: {status['is_collecting']}")
        print(f"✅ Fetch interval: {status['fetch_interval_minutes']} minutes")
        
        return True
        
    except Exception as e:
        print(f"❌ Data collector test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("🌬️ Real-World Air Quality Dashboard - Test Suite")
    print("=" * 60)
    
    tests = [
        ("Module Imports", test_imports),
        ("API Connection", test_api_connection),
        ("Database Operations", test_database),
        ("AQI Calculator", test_aqi_calculator),
        ("Data Collector", test_data_collector)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
    
    print("\n" + "=" * 60)
    print(f"🎯 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The application is ready to run.")
        print("\n🚀 To start the dashboard, run:")
        print("   python main.py")
        print("\n📊 Then open your browser to: http://localhost:8501")
    else:
        print("⚠️ Some tests failed. Please check the error messages above.")
        print("💡 Make sure you have an internet connection for API tests.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)