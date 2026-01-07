"""
Main entry point for the Real-World Air Quality Dashboard.
"""

import sys
import os
import logging
from datetime import datetime

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.config import LOG_LEVEL, LOG_FORMAT, LOG_FILE

def setup_logging():
    """Setup logging configuration."""
    # Create logs directory if it doesn't exist
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format=LOG_FORMAT,
        handlers=[
            logging.FileHandler(LOG_FILE),
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    """Main entry point."""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    print("🌬️  Real-World Air Quality Dashboard")
    print("=" * 50)
    print("Starting application...")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)
    
    try:
        # Import and run Streamlit app
        import subprocess
        import sys
        
        # Get the path to the streamlit app
        app_path = os.path.join(os.path.dirname(__file__), 'src', 'streamlit_app.py')
        
        # Run Streamlit
        cmd = [sys.executable, '-m', 'streamlit', 'run', app_path, '--server.port=8501']
        
        print("🚀 Starting Streamlit dashboard...")
        print("📊 Dashboard will be available at: http://localhost:8501")
        print("🔧 Use Ctrl+C to stop the application")
        print("=" * 50)
        
        # Run the command
        subprocess.run(cmd)
        
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
        logger.info("Application stopped by user")
    except Exception as e:
        print(f"❌ Error starting application: {e}")
        logger.error(f"Error starting application: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()