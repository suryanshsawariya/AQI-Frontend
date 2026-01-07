#!/usr/bin/env python3
"""
Simple launcher for the OpenAQ Dashboard.
"""

import subprocess
import sys
import os

def main():
    """Launch the dashboard."""
    print("🌬️ Launching OpenAQ Air Quality Dashboard...")
    print("📊 Dashboard will be available at: http://localhost:8502")
    print("🔧 Use Ctrl+C to stop")
    print("=" * 50)
    
    try:
        # Change to the openaq_dashboard directory
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
        
        # Run the dashboard
        subprocess.run([sys.executable, "run_dashboard.py"])
        
    except KeyboardInterrupt:
        print("\n👋 Dashboard stopped")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()