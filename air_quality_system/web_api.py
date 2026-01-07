"""
Web API module for the Air Quality Prediction and Control System.

Provides REST API endpoints and WebSocket connections for the web dashboard.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
import uvicorn

from .utils import get_logger
from .models import SensorReading, Prediction, ControlAction
from .main import AirQualitySystem


logger = get_logger(__name__)


class WebSocketManager:
    """Manages WebSocket connections for real-time updates."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Error sending WebSocket message: {e}")
            self.disconnect(websocket)
    
    async def broadcast(self, message: str):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting to WebSocket: {e}")
                disconnected.append(connection)
        
        # Remove disconnected connections
        for conn in disconnected:
            self.disconnect(conn)


class AirQualityWebAPI:
    """Web API for Air Quality System with dashboard interface."""
    
    def __init__(self, air_quality_system: AirQualitySystem):
        self.system = air_quality_system
        self.app = FastAPI(
            title="Air Quality Prediction and Control System",
            description="Web dashboard for monitoring and controlling air quality",
            version="1.0.0"
        )
        self.websocket_manager = WebSocketManager()
        self.templates = Jinja2Templates(directory="air_quality_system/templates")
        
        # Setup routes
        self._setup_routes()
        
        # Setup static files
        self.app.mount("/static", StaticFiles(directory="air_quality_system/static"), name="static")
        
        logger.info("Web API initialized")
    
    def _setup_routes(self):
        """Setup all API routes and WebSocket endpoints."""
        
        # Dashboard route
        @self.app.get("/", response_class=HTMLResponse)
        async def dashboard(request: Request):
            """Main dashboard page."""
            return self.templates.TemplateResponse("dashboard.html", {"request": request})
        
        # API Routes
        @self.app.get("/api/status")
        async def get_system_status():
            """Get current system status."""
            try:
                status = self.system.get_system_status()
                return {"success": True, "data": status}
            except Exception as e:
                logger.error(f"Error getting system status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/current-aqi")
        async def get_current_aqi():
            """Get current AQI reading and prediction."""
            try:
                # Get latest sensor reading
                latest_reading = self.system.data_persistence.get_latest_sensor_reading()
                
                # Get latest prediction
                latest_prediction = self.system.data_persistence.get_latest_prediction()
                
                return {
                    "success": True,
                    "data": {
                        "sensor_reading": latest_reading.to_dict() if latest_reading else None,
                        "prediction": latest_prediction.to_dict() if latest_prediction else None,
                        "timestamp": datetime.now().isoformat()
                    }
                }
            except Exception as e:
                logger.error(f"Error getting current AQI: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/sensors")
        async def get_sensor_status():
            """Get status of all sensors."""
            try:
                sensor_status = {}
                for sensor_id, sensor in self.system.sensor_fusion.sensors.items():
                    sensor_status[sensor_id] = {
                        "id": sensor_id,
                        "type": sensor.config.sensor_type,
                        "status": "connected",  # Simplified for demo
                        "last_reading": datetime.now().isoformat()
                    }
                
                return {"success": True, "data": sensor_status}
            except Exception as e:
                logger.error(f"Error getting sensor status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/predictions")
        async def get_predictions(hours: int = 24):
            """Get predictions for the specified number of hours."""
            try:
                # Get recent predictions from database
                predictions = self.system.data_persistence.get_recent_predictions(hours=hours)
                
                prediction_data = []
                for pred in predictions:
                    prediction_data.append({
                        "timestamp": pred.timestamp.isoformat(),
                        "aqi_value": pred.aqi_value,
                        "aqi_category": pred.aqi_category.value,
                        "confidence": pred.confidence,
                        "forecast_hours": pred.forecast_hours
                    })
                
                return {"success": True, "data": prediction_data}
            except Exception as e:
                logger.error(f"Error getting predictions: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/control-actions")
        async def get_control_actions(hours: int = 24):
            """Get recent control actions."""
            try:
                actions = self.system.data_persistence.get_recent_control_actions(hours=hours)
                
                action_data = []
                for action in actions:
                    action_data.append({
                        "timestamp": action.timestamp.isoformat(),
                        "action_type": action.action_type.value,
                        "device_id": action.device_id,
                        "parameters": action.parameters,
                        "success": True  # Simplified for demo
                    })
                
                return {"success": True, "data": action_data}
            except Exception as e:
                logger.error(f"Error getting control actions: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/historical-data")
        async def get_historical_data(days: int = 7):
            """Get historical sensor and prediction data."""
            try:
                # Get historical data from database
                end_time = datetime.now()
                start_time = end_time - timedelta(days=days)
                
                historical_data = self.system.data_persistence.get_historical_data(
                    start_time, end_time
                )
                
                return {"success": True, "data": historical_data}
            except Exception as e:
                logger.error(f"Error getting historical data: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/control-action")
        async def trigger_control_action(action_data: dict):
            """Manually trigger a control action."""
            try:
                from .models import ActionType
                
                # Create control action from request
                action = ControlAction(
                    action_type=ActionType(action_data.get("action_type", "activate")),
                    device_id=action_data.get("device_id", "manual_device"),
                    parameters=action_data.get("parameters", {}),
                    priority=action_data.get("priority", 5),
                    trigger_prediction=None,  # Manual action
                    execution_time=datetime.now()
                )
                
                # Execute the action
                success = self.system.control_system.execute_action(action, None)
                
                # Store in database
                self.system.data_persistence.store_control_action(action, success)
                
                # Broadcast update to WebSocket clients
                await self.websocket_manager.broadcast(json.dumps({
                    "type": "control_action",
                    "data": {
                        "action": action.to_dict(),
                        "success": success,
                        "timestamp": datetime.now().isoformat()
                    }
                }))
                
                return {"success": success, "message": "Control action executed"}
            except Exception as e:
                logger.error(f"Error executing control action: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/system-report")
        async def get_system_report(report_type: str = "daily"):
            """Generate system report."""
            try:
                report = self.system.generate_system_report(report_type)
                return {"success": True, "data": report}
            except Exception as e:
                logger.error(f"Error generating system report: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # WebSocket endpoint for real-time updates
        @self.app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            await self.websocket_manager.connect(websocket)
            try:
                while True:
                    # Send periodic updates
                    await asyncio.sleep(5)  # Update every 5 seconds
                    
                    # Get current system status
                    status = self.system.get_system_status()
                    
                    # Send update to client
                    await self.websocket_manager.send_personal_message(
                        json.dumps({
                            "type": "status_update",
                            "data": status,
                            "timestamp": datetime.now().isoformat()
                        }),
                        websocket
                    )
                    
            except WebSocketDisconnect:
                self.websocket_manager.disconnect(websocket)
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
                self.websocket_manager.disconnect(websocket)
    
    async def broadcast_sensor_update(self, sensor_reading: SensorReading):
        """Broadcast sensor reading update to all connected clients."""
        message = json.dumps({
            "type": "sensor_update",
            "data": sensor_reading.to_dict(),
            "timestamp": datetime.now().isoformat()
        })
        await self.websocket_manager.broadcast(message)
    
    async def broadcast_prediction_update(self, prediction: Prediction):
        """Broadcast prediction update to all connected clients."""
        message = json.dumps({
            "type": "prediction_update",
            "data": prediction.to_dict(),
            "timestamp": datetime.now().isoformat()
        })
        await self.websocket_manager.broadcast(message)
    
    def run(self, host: str = "0.0.0.0", port: int = 8000):
        """Run the web server."""
        logger.info(f"Starting web server on {host}:{port}")
        uvicorn.run(self.app, host=host, port=port, log_level="info")


def create_web_api(air_quality_system: AirQualitySystem) -> AirQualityWebAPI:
    """Create and configure the web API."""
    return AirQualityWebAPI(air_quality_system)