"""
Core data models for the Air Quality Prediction and Control System.

This module defines the fundamental data structures used throughout the system
for sensor readings, predictions, control actions, and explanations.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
import json


class AQICategory(Enum):
    """Air Quality Index categories based on EPA standards."""
    GOOD = "Good"
    MODERATE = "Moderate"
    UNHEALTHY_FOR_SENSITIVE = "Unhealthy for Sensitive Groups"
    UNHEALTHY = "Unhealthy"
    VERY_UNHEALTHY = "Very Unhealthy"
    HAZARDOUS = "Hazardous"


class ActionType(Enum):
    """Types of control actions that can be executed."""
    AIR_PURIFIER_ON = "air_purifier_on"
    AIR_PURIFIER_OFF = "air_purifier_off"
    VENTILATION_INCREASE = "ventilation_increase"
    VENTILATION_DECREASE = "ventilation_decrease"
    ALERT_NOTIFICATION = "alert_notification"
    HVAC_ADJUST = "hvac_adjust"


@dataclass
class SensorReading:
    """
    Represents a single reading from all sensors at a specific timestamp.
    
    Attributes:
        timestamp: When the reading was taken (microsecond precision)
        pm25: PM2.5 concentration in μg/m³
        pm10: PM10 concentration in μg/m³
        no2: NO2 concentration in ppb
        so2: SO2 concentration in ppb
        co: CO concentration in ppm
        o3: O3 concentration in ppb
        temperature: Temperature in °C
        humidity: Relative humidity in %
        wind_speed: Wind speed in m/s
        sensor_status: Status of each sensor (True = working, False = failed)
    """
    timestamp: datetime
    pm25: float
    pm10: float
    no2: float
    so2: float
    co: float
    o3: float
    temperature: float
    humidity: float
    wind_speed: float
    sensor_status: Dict[str, bool] = field(default_factory=dict)
    
    def __post_init__(self):
        """Initialize sensor status if not provided."""
        if not self.sensor_status:
            self.sensor_status = {
                "pm25": True,
                "pm10": True,
                "no2": True,
                "so2": True,
                "co": True,
                "o3": True,
                "temperature": True,
                "humidity": True,
                "wind_speed": True,
            }
    
    def is_valid(self) -> bool:
        """Check if the sensor reading contains valid data."""
        # Check for negative values (invalid for pollutant concentrations)
        pollutant_values = [self.pm25, self.pm10, self.no2, self.so2, self.co, self.o3]
        if any(val < 0 for val in pollutant_values):
            return False
        
        # Check for reasonable ranges
        if not (-50 <= self.temperature <= 60):  # °C
            return False
        if not (0 <= self.humidity <= 100):  # %
            return False
        if not (0 <= self.wind_speed <= 50):  # m/s
            return False
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "pm25": self.pm25,
            "pm10": self.pm10,
            "no2": self.no2,
            "so2": self.so2,
            "co": self.co,
            "o3": self.o3,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "wind_speed": self.wind_speed,
            "sensor_status": self.sensor_status,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SensorReading":
        """Create instance from dictionary."""
        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class Prediction:
    """
    Represents an AQI prediction with confidence and contributing factors.
    
    Attributes:
        timestamp: When the prediction was made
        forecast_horizon: Hours into the future this prediction covers
        aqi_value: Predicted AQI numerical value
        aqi_category: Predicted AQI category
        confidence: Confidence level (0.0 to 1.0)
        contributing_factors: List of factors that influenced this prediction
    """
    timestamp: datetime
    forecast_horizon: int
    aqi_value: float
    aqi_category: AQICategory
    confidence: float
    contributing_factors: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate prediction data."""
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("Confidence must be between 0.0 and 1.0")
        if self.forecast_horizon <= 0:
            raise ValueError("Forecast horizon must be positive")
        if self.aqi_value < 0:
            raise ValueError("AQI value cannot be negative")
    
    def is_high_confidence(self) -> bool:
        """Check if prediction has high confidence (>= 0.7)."""
        return self.confidence >= 0.7
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "forecast_horizon": self.forecast_horizon,
            "aqi_value": self.aqi_value,
            "aqi_category": self.aqi_category.value,
            "confidence": self.confidence,
            "contributing_factors": self.contributing_factors,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Prediction":
        """Create instance from dictionary."""
        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        data["aqi_category"] = AQICategory(data["aqi_category"])
        return cls(**data)


@dataclass
class ControlAction:
    """
    Represents a control action to be executed by the system.
    
    Attributes:
        action_type: Type of action to execute
        device_id: Identifier of the target device
        parameters: Action-specific parameters
        priority: Priority level (1 = highest, 10 = lowest)
        trigger_prediction: The prediction that triggered this action
        execution_time: When this action should be executed
    """
    action_type: ActionType
    device_id: str
    parameters: Dict[str, Any]
    priority: int
    trigger_prediction: Prediction
    execution_time: datetime
    
    def __post_init__(self):
        """Validate control action data."""
        if not (1 <= self.priority <= 10):
            raise ValueError("Priority must be between 1 and 10")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "action_type": self.action_type.value,
            "device_id": self.device_id,
            "parameters": self.parameters,
            "priority": self.priority,
            "trigger_prediction": self.trigger_prediction.to_dict(),
            "execution_time": self.execution_time.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ControlAction":
        """Create instance from dictionary."""
        data["action_type"] = ActionType(data["action_type"])
        data["trigger_prediction"] = Prediction.from_dict(data["trigger_prediction"])
        data["execution_time"] = datetime.fromisoformat(data["execution_time"])
        return cls(**data)


@dataclass
class Explanation:
    """
    Represents an explanation for a prediction or control action.
    
    Attributes:
        prediction_id: ID of the prediction being explained
        shap_values: SHAP feature importance values
        lime_explanation: LIME explanation text
        feature_importance: Ranked list of (feature, importance) tuples
        human_readable: Human-readable explanation text
        confidence_factors: Factors affecting prediction confidence
    """
    prediction_id: str
    shap_values: Dict[str, float]
    lime_explanation: str
    feature_importance: List[Tuple[str, float]]
    human_readable: str
    confidence_factors: List[str] = field(default_factory=list)
    
    def get_top_features(self, n: int = 3) -> List[Tuple[str, float]]:
        """Get the top N most important features."""
        return sorted(self.feature_importance, key=lambda x: abs(x[1]), reverse=True)[:n]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "prediction_id": self.prediction_id,
            "shap_values": self.shap_values,
            "lime_explanation": self.lime_explanation,
            "feature_importance": self.feature_importance,
            "human_readable": self.human_readable,
            "confidence_factors": self.confidence_factors,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Explanation":
        """Create instance from dictionary."""
        return cls(**data)


# Utility functions for data model operations
def serialize_to_json(obj) -> str:
    """Serialize any data model to JSON string."""
    if hasattr(obj, 'to_dict'):
        return json.dumps(obj.to_dict(), indent=2)
    else:
        raise ValueError(f"Object of type {type(obj)} is not serializable")


def aqi_value_to_category(aqi_value: float) -> AQICategory:
    """Convert numerical AQI value to category."""
    if aqi_value <= 50:
        return AQICategory.GOOD
    elif aqi_value <= 100:
        return AQICategory.MODERATE
    elif aqi_value <= 150:
        return AQICategory.UNHEALTHY_FOR_SENSITIVE
    elif aqi_value <= 200:
        return AQICategory.UNHEALTHY
    elif aqi_value <= 300:
        return AQICategory.VERY_UNHEALTHY
    else:
        return AQICategory.HAZARDOUS