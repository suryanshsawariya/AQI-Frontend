"""
Air Quality Prediction and Control System

A distributed IoT solution that combines multi-sensor data fusion, 
deep learning forecasting, and automated control mechanisms for 
proactive air quality management.
"""

__version__ = "0.1.0"
__author__ = "Air Quality System Team"

from .models import SensorReading, Prediction, ControlAction, Explanation
from .sensor_fusion import SensorFusionModule
from .aqi_predictor import AQIPredictor
from .xai_engine import XAIEngine
from .control_system import ControlActionSystem
from .edge_controller import EdgeController

__all__ = [
    "SensorReading",
    "Prediction", 
    "ControlAction",
    "Explanation",
    "SensorFusionModule",
    "AQIPredictor",
    "XAIEngine",
    "ControlActionSystem",
    "EdgeController",
]