"""
Web Server launcher for the Air Quality Dashboard.

This module provides a standalone web server that can run alongside
or independently of the main air quality system.
"""

import asyncio
import threading
import time
from typing import Optional

from .main import AirQualitySystem
from .web_api import create_web_api
from .utils import get_logger

logger = get_logger(__name__)


class AirQualityWebServer:
    """
    Web server for the Air Quality Dashboard.
    
    Can run the air quality system and web dashboard together,
    or serve as a dashboard-only interface to an existing system.
    """
    
    def __init__(self, 
                 host: str = "0.0.0.0", 
                 port: int = 8000,
                 edge_mode: bool = False,
                 dashboard_only: bool = False):
        """
        Initialize the web server.
        
        Args:
            host: Host address to bind to
            port: Port to listen on
            edge_mode: Run air quality system in edge mode
            dashboard_only: Only run dashboard, don't start air quality system
        """
        self.host = host
        self.port = port
        self.edge_mode = edge_mode
        self.dashboard_only = dashboard_only
        
        self.air_quality_system: Optional[AirQualitySystem] = None
        self.web_api = None
        self.system_thread: Optional[threading.Thread] = None
        self.running = False
        
        logger.info(f"Web server initialized - Host: {host}, Port: {port}, "
                   f"Edge mode: {edge_mode}, Dashboard only: {dashboard_only}")
    
    def start(self):
        """Start the web server and optionally the air quality system."""
        try:
            logger.info("Starting Air Quality Web Server...")
            self.running = True
            
            if not self.dashboard_only:
                # Initialize and start the air quality system
                logger.info("Initializing Air Quality System...")
                self.air_quality_system = AirQualitySystem(edge_mode=self.edge_mode)
                
                # Start the system in a separate thread
                self.system_thread = threading.Thread(
                    target=self._run_air_quality_system,
                    daemon=True
                )
                self.system_thread.start()
                
                # Wait a moment for system to initialize
                time.sleep(2)
            else:
                # Create a minimal system for dashboard-only mode
                logger.info("Creating minimal system for dashboard-only mode...")
                self.air_quality_system = AirQualitySystem(edge_mode=True)
            
            # Create and start the web API
            logger.info("Starting web dashboard...")
            self.web_api = create_web_api(self.air_quality_system)
            
            # Run the web server
            self.web_api.run(host=self.host, port=self.port)
            
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt")
            self.stop()
        except Exception as e:
            logger.error(f"Error starting web server: {e}")
            self.stop()
            raise
    
    def stop(self):
        """Stop the web server and air quality system."""
        logger.info("Stopping Air Quality Web Server...")
        self.running = False
        
        try:
            if self.air_quality_system and not self.dashboard_only:
                self.air_quality_system.stop()
            
            if self.system_thread and self.system_thread.is_alive():
                self.system_thread.join(timeout=5)
            
            logger.info("Web server stopped successfully")
            
        except Exception as e:
            logger.error(f"Error stopping web server: {e}")
    
    def _run_air_quality_system(self):
        """Run the air quality system in a separate thread."""
        try:
            logger.info("Starting Air Quality System in background thread...")
            self.air_quality_system.start()
        except Exception as e:
            logger.error(f"Error in air quality system thread: {e}")
            if not self.edge_mode:
                self.running = False


def main():
    """Main entry point for the web server."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Air Quality Dashboard Web Server")
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host address to bind to (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000)"
    )
    parser.add_argument(
        "--edge-mode",
        action="store_true",
        help="Run air quality system in edge mode"
    )
    parser.add_argument(
        "--dashboard-only",
        action="store_true",
        help="Only run dashboard, don't start air quality system"
    )
    
    args = parser.parse_args()
    
    try:
        server = AirQualityWebServer(
            host=args.host,
            port=args.port,
            edge_mode=args.edge_mode,
            dashboard_only=args.dashboard_only
        )
        
        print(f"\n🌬️  Air Quality Dashboard Starting...")
        print(f"📊 Dashboard URL: http://{args.host}:{args.port}")
        print(f"🔧 Edge Mode: {'Enabled' if args.edge_mode else 'Disabled'}")
        print(f"📱 Dashboard Only: {'Yes' if args.dashboard_only else 'No'}")
        print(f"🚀 Starting server...\n")
        
        server.start()
        
    except KeyboardInterrupt:
        print("\n👋 Shutdown requested by user")
    except Exception as e:
        print(f"❌ Server startup failed: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())