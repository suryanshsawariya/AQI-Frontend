"""
Custom exception classes for the Air Quality System.

Provides specific exception types for different system components
to enable better error handling and debugging.
"""

from typing import Optional, Any


class AQISystemError(Exception):
    """Base exception class for all Air Quality System errors."""
    
    def __init__(self, message: str, component: Optional[str] = None, details: Optional[Any] = None):
        self.message = message
        self.component = component
        self.details = details
        super().__init__(self.message)
    
    def __str__(self) -> str:
        if self.component:
            return f"[{self.component}] {self.message}"
        return self.message


class SensorError(AQISystemError):
    """Exception raised for sensor-related errors."""
    
    def __init__(self, message: str, sensor_id: Optional[str] = None, sensor_type: Optional[str] = None):
        self.sensor_id = sensor_id
        self.sensor_type = sensor_type
        super().__init__(message, component="SensorFusion", details={"sensor_id": sensor_id, "sensor_type": sensor_type})


class PredictionError(AQISystemError):
    """Exception raised for prediction-related errors."""
    
    def __init__(self, message: str, model_name: Optional[str] = None, input_data: Optional[Any] = None):
        self.model_name = model_name
        self.input_data = input_data
        super().__init__(message, component="AQIPredictor", details={"model_name": model_name})


class ControlError(AQISystemError):
    """Exception raised for control action errors."""
    
    def __init__(self, message: str, device_id: Optional[str] = None, action_type: Optional[str] = None):
        self.device_id = device_id
        self.action_type = action_type
        super().__init__(message, component="ControlSystem", details={"device_id": device_id, "action_type": action_type})


class EdgeControllerError(AQISystemError):
    """Exception raised for edge controller errors."""
    
    def __init__(self, message: str, resource_type: Optional[str] = None, current_usage: Optional[float] = None):
        self.resource_type = resource_type
        self.current_usage = current_usage
        super().__init__(message, component="EdgeController", details={"resource_type": resource_type, "usage": current_usage})


class XAIError(AQISystemError):
    """Exception raised for explainable AI errors."""
    
    def __init__(self, message: str, explanation_type: Optional[str] = None):
        self.explanation_type = explanation_type
        super().__init__(message, component="XAIEngine", details={"explanation_type": explanation_type})


class DataProcessingError(AQISystemError):
    """Exception raised for data processing errors."""
    
    def __init__(self, message: str, data_type: Optional[str] = None, processing_stage: Optional[str] = None):
        self.data_type = data_type
        self.processing_stage = processing_stage
        super().__init__(message, component="DataProcessing", details={"data_type": data_type, "stage": processing_stage})


# Error handling utilities
def handle_sensor_failure(sensor_id: str, error: Exception, logger) -> None:
    """
    Handle sensor failure gracefully.
    
    Args:
        sensor_id: ID of the failed sensor
        error: The exception that occurred
        logger: Logger instance for recording the failure
    """
    logger.error(f"Sensor {sensor_id} failed: {error}")
    # Additional recovery logic can be added here


def handle_prediction_failure(error: Exception, logger, fallback_value: Optional[float] = None) -> Optional[float]:
    """
    Handle prediction failure with fallback.
    
    Args:
        error: The prediction error
        logger: Logger instance
        fallback_value: Optional fallback AQI value
        
    Returns:
        Fallback value or None if no fallback available
    """
    logger.error(f"Prediction failed: {error}")
    if fallback_value is not None:
        logger.warning(f"Using fallback AQI value: {fallback_value}")
        return fallback_value
    return None


def handle_control_failure(device_id: str, action_type: str, error: Exception, logger) -> None:
    """
    Handle control action failure.
    
    Args:
        device_id: ID of the device that failed
        action_type: Type of action that failed
        error: The exception that occurred
        logger: Logger instance
    """
    logger.error(f"Control action failed - Device: {device_id}, Action: {action_type}, Error: {error}")
    # Additional recovery logic can be added here