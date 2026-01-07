"""
Control Action System Module for automated responses based on predictions.

This module implements automated control actions including air purifiers,
ventilation systems, and alert mechanisms with priority-based execution.
"""

import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from queue import PriorityQueue, Empty
from enum import Enum
import json

from .models import ControlAction, Prediction, ActionType, AQICategory
from .utils import get_logger, ControlError
from .utils.error_handling import handle_control_failure

logger = get_logger(__name__)


class DeviceStatus(Enum):
    """Status of control devices."""
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"
    MAINTENANCE = "maintenance"


@dataclass
class DeviceConfig:
    """Configuration for control devices."""
    device_id: str
    device_type: str
    capabilities: List[str]
    max_power: float = 100.0
    response_time_seconds: float = 5.0
    enabled: bool = True


@dataclass
class ActionThreshold:
    """Threshold configuration for triggering actions."""
    aqi_category: AQICategory
    action_type: ActionType
    device_id: str
    parameters: Dict[str, Any]
    priority: int = 5


class DeviceInterface:
    """Abstract interface for control devices."""
    
    def __init__(self, config: DeviceConfig):
        self.config = config
        self.status = DeviceStatus.OFFLINE
        self.last_action_time: Optional[datetime] = None
        self.current_settings: Dict[str, Any] = {}
        self.action_history: List[Dict[str, Any]] = []
    
    def connect(self) -> bool:
        """
        Connect to the device.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Simulate device connection
            logger.info(f"Connecting to device {self.config.device_id}")
            time.sleep(0.1)  # Simulate connection delay
            self.status = DeviceStatus.ONLINE
            return True
        except Exception as e:
            logger.error(f"Failed to connect to device {self.config.device_id}: {e}")
            self.status = DeviceStatus.ERROR
            return False
    
    def disconnect(self) -> bool:
        """Disconnect from the device."""
        self.status = DeviceStatus.OFFLINE
        logger.info(f"Disconnected from device {self.config.device_id}")
        return True
    
    def execute_action(self, action: ControlAction) -> bool:
        """
        Execute a control action on the device.
        
        Args:
            action: ControlAction to execute
            
        Returns:
            True if action executed successfully, False otherwise
        """
        if self.status != DeviceStatus.ONLINE:
            logger.error(f"Device {self.config.device_id} is not online")
            return False
        
        try:
            logger.info(f"Executing {action.action_type.value} on device {self.config.device_id}")
            
            # Simulate action execution based on device type
            if self.config.device_type == "air_purifier":
                return self._execute_air_purifier_action(action)
            elif self.config.device_type == "ventilation":
                return self._execute_ventilation_action(action)
            elif self.config.device_type == "alert_system":
                return self._execute_alert_action(action)
            elif self.config.device_type == "hvac":
                return self._execute_hvac_action(action)
            else:
                logger.warning(f"Unknown device type: {self.config.device_type}")
                return False
                
        except Exception as e:
            logger.error(f"Action execution failed on device {self.config.device_id}: {e}")
            return False
    
    def _execute_air_purifier_action(self, action: ControlAction) -> bool:
        """Execute air purifier specific actions."""
        if action.action_type == ActionType.AIR_PURIFIER_ON:
            speed = action.parameters.get('speed', 'medium')
            self.current_settings['power'] = True
            self.current_settings['speed'] = speed
            logger.info(f"Air purifier {self.config.device_id} turned ON at {speed} speed")
            
        elif action.action_type == ActionType.AIR_PURIFIER_OFF:
            self.current_settings['power'] = False
            logger.info(f"Air purifier {self.config.device_id} turned OFF")
            
        else:
            logger.warning(f"Unsupported action {action.action_type} for air purifier")
            return False
        
        self.last_action_time = datetime.now()
        self._log_action(action)
        return True
    
    def _execute_ventilation_action(self, action: ControlAction) -> bool:
        """Execute ventilation system specific actions."""
        if action.action_type == ActionType.VENTILATION_INCREASE:
            current_speed = self.current_settings.get('fan_speed', 50)
            new_speed = min(100, current_speed + action.parameters.get('increase', 20))
            self.current_settings['fan_speed'] = new_speed
            logger.info(f"Ventilation {self.config.device_id} speed increased to {new_speed}%")
            
        elif action.action_type == ActionType.VENTILATION_DECREASE:
            current_speed = self.current_settings.get('fan_speed', 50)
            new_speed = max(0, current_speed - action.parameters.get('decrease', 20))
            self.current_settings['fan_speed'] = new_speed
            logger.info(f"Ventilation {self.config.device_id} speed decreased to {new_speed}%")
            
        else:
            logger.warning(f"Unsupported action {action.action_type} for ventilation")
            return False
        
        self.last_action_time = datetime.now()
        self._log_action(action)
        return True
    
    def _execute_alert_action(self, action: ControlAction) -> bool:
        """Execute alert system specific actions."""
        if action.action_type == ActionType.ALERT_NOTIFICATION:
            message = action.parameters.get('message', 'Air quality alert')
            severity = action.parameters.get('severity', 'medium')
            
            self.current_settings['last_alert'] = {
                'message': message,
                'severity': severity,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"Alert sent from {self.config.device_id}: {message} (severity: {severity})")
            
        else:
            logger.warning(f"Unsupported action {action.action_type} for alert system")
            return False
        
        self.last_action_time = datetime.now()
        self._log_action(action)
        return True
    
    def _execute_hvac_action(self, action: ControlAction) -> bool:
        """Execute HVAC system specific actions."""
        if action.action_type == ActionType.HVAC_ADJUST:
            temperature = action.parameters.get('temperature')
            humidity = action.parameters.get('humidity')
            
            if temperature is not None:
                self.current_settings['target_temperature'] = temperature
                logger.info(f"HVAC {self.config.device_id} temperature set to {temperature}°C")
            
            if humidity is not None:
                self.current_settings['target_humidity'] = humidity
                logger.info(f"HVAC {self.config.device_id} humidity set to {humidity}%")
                
        else:
            logger.warning(f"Unsupported action {action.action_type} for HVAC")
            return False
        
        self.last_action_time = datetime.now()
        self._log_action(action)
        return True
    
    def _log_action(self, action: ControlAction) -> None:
        """Log action execution for history tracking."""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'action_type': action.action_type.value,
            'parameters': action.parameters,
            'priority': action.priority,
            'trigger_aqi': action.trigger_prediction.aqi_value,
            'trigger_category': action.trigger_prediction.aqi_category.value
        }
        
        self.action_history.append(log_entry)
        
        # Keep only recent history (last 100 actions)
        if len(self.action_history) > 100:
            self.action_history = self.action_history[-100:]
    
    def get_status(self) -> Dict[str, Any]:
        """Get current device status and settings."""
        return {
            'device_id': self.config.device_id,
            'device_type': self.config.device_type,
            'status': self.status.value,
            'enabled': self.config.enabled,
            'last_action': self.last_action_time.isoformat() if self.last_action_time else None,
            'current_settings': self.current_settings,
            'action_count': len(self.action_history)
        }


class ControlActionSystem:
    """
    Automated control action system for air quality management.
    
    Implements Requirements:
    - 4.1: Activate mitigation devices when AQI exceeds "Moderate" threshold
    - 4.2: Interface with air purifiers, ventilation systems, and alert mechanisms
    - 4.3: Log action type, timestamp, and triggering prediction
    - 4.4: Support configurable action thresholds for different AQI categories
    - 4.5: Prioritize actions based on predicted severity
    """
    
    def __init__(self):
        """Initialize the control action system."""
        self.devices: Dict[str, DeviceInterface] = {}
        self.action_thresholds: List[ActionThreshold] = []
        self.action_queue: PriorityQueue = PriorityQueue()
        self.is_running = False
        self.executor_thread: Optional[threading.Thread] = None
        self.action_log: List[Dict[str, Any]] = []
        
        # Initialize default devices and thresholds
        self._initialize_default_devices()
        self._initialize_default_thresholds()
        
        logger.info("ControlActionSystem initialized")
    
    def _initialize_default_devices(self) -> None:
        """Initialize default control devices."""
        default_devices = [
            DeviceConfig("air_purifier_01", "air_purifier", ["on", "off", "speed_control"]),
            DeviceConfig("air_purifier_02", "air_purifier", ["on", "off", "speed_control"]),
            DeviceConfig("ventilation_01", "ventilation", ["speed_control", "direction"]),
            DeviceConfig("alert_system_01", "alert_system", ["notifications", "visual_alerts"]),
            DeviceConfig("hvac_01", "hvac", ["temperature", "humidity", "air_circulation"])
        ]
        
        for config in default_devices:
            device = DeviceInterface(config)
            self.devices[config.device_id] = device
            logger.debug(f"Initialized device: {config.device_id} ({config.device_type})")
    
    def _initialize_default_thresholds(self) -> None:
        """Initialize default action thresholds."""
        self.action_thresholds = [
            # Moderate AQI (51-100)
            ActionThreshold(
                AQICategory.MODERATE,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_01",
                {"speed": "low"},
                priority=3
            ),
            ActionThreshold(
                AQICategory.MODERATE,
                ActionType.ALERT_NOTIFICATION,
                "alert_system_01",
                {"message": "Air quality is moderate - sensitive individuals should limit outdoor activities", "severity": "low"},
                priority=4
            ),
            
            # Unhealthy for Sensitive Groups (101-150)
            ActionThreshold(
                AQICategory.UNHEALTHY_FOR_SENSITIVE,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_01",
                {"speed": "medium"},
                priority=2
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY_FOR_SENSITIVE,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_02",
                {"speed": "low"},
                priority=3
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY_FOR_SENSITIVE,
                ActionType.VENTILATION_INCREASE,
                "ventilation_01",
                {"increase": 30},
                priority=2
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY_FOR_SENSITIVE,
                ActionType.ALERT_NOTIFICATION,
                "alert_system_01",
                {"message": "Air quality is unhealthy for sensitive groups - avoid outdoor activities", "severity": "medium"},
                priority=3
            ),
            
            # Unhealthy (151-200)
            ActionThreshold(
                AQICategory.UNHEALTHY,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_01",
                {"speed": "high"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_02",
                {"speed": "medium"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY,
                ActionType.VENTILATION_INCREASE,
                "ventilation_01",
                {"increase": 50},
                priority=1
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY,
                ActionType.HVAC_ADJUST,
                "hvac_01",
                {"temperature": 22, "humidity": 45},
                priority=2
            ),
            ActionThreshold(
                AQICategory.UNHEALTHY,
                ActionType.ALERT_NOTIFICATION,
                "alert_system_01",
                {"message": "Air quality is unhealthy - everyone should avoid outdoor activities", "severity": "high"},
                priority=1
            ),
            
            # Very Unhealthy (201-300)
            ActionThreshold(
                AQICategory.VERY_UNHEALTHY,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_01",
                {"speed": "maximum"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.VERY_UNHEALTHY,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_02",
                {"speed": "high"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.VERY_UNHEALTHY,
                ActionType.VENTILATION_INCREASE,
                "ventilation_01",
                {"increase": 80},
                priority=1
            ),
            ActionThreshold(
                AQICategory.VERY_UNHEALTHY,
                ActionType.ALERT_NOTIFICATION,
                "alert_system_01",
                {"message": "Air quality is very unhealthy - health alert in effect", "severity": "critical"},
                priority=1
            ),
            
            # Hazardous (301+)
            ActionThreshold(
                AQICategory.HAZARDOUS,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_01",
                {"speed": "maximum"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.HAZARDOUS,
                ActionType.AIR_PURIFIER_ON,
                "air_purifier_02",
                {"speed": "maximum"},
                priority=1
            ),
            ActionThreshold(
                AQICategory.HAZARDOUS,
                ActionType.VENTILATION_INCREASE,
                "ventilation_01",
                {"increase": 100},
                priority=1
            ),
            ActionThreshold(
                AQICategory.HAZARDOUS,
                ActionType.ALERT_NOTIFICATION,
                "alert_system_01",
                {"message": "HAZARDOUS air quality - emergency conditions, stay indoors", "severity": "emergency"},
                priority=1
            )
        ]
        
        logger.info(f"Initialized {len(self.action_thresholds)} action thresholds")
    
    def start_system(self) -> None:
        """Start the control action system."""
        if self.is_running:
            logger.warning("Control action system is already running")
            return
        
        # Connect to all devices
        connected_devices = 0
        for device in self.devices.values():
            if device.connect():
                connected_devices += 1
        
        logger.info(f"Connected to {connected_devices}/{len(self.devices)} devices")
        
        # Start action executor thread
        self.is_running = True
        self.executor_thread = threading.Thread(target=self._action_executor_loop, daemon=True)
        self.executor_thread.start()
        
        logger.info("Control action system started")
    
    def stop_system(self) -> None:
        """Stop the control action system."""
        self.is_running = False
        
        if self.executor_thread and self.executor_thread.is_alive():
            self.executor_thread.join(timeout=5.0)
        
        # Disconnect from all devices
        for device in self.devices.values():
            device.disconnect()
        
        logger.info("Control action system stopped")
    
    def process_prediction(self, prediction: Prediction) -> List[ControlAction]:
        """
        Process a prediction and determine required control actions.
        
        Args:
            prediction: AQI prediction to process
            
        Returns:
            List of control actions to execute
            
        Implements Requirements 4.1, 4.4, 4.5
        """
        actions = []
        
        # Find applicable thresholds for this prediction
        applicable_thresholds = [
            threshold for threshold in self.action_thresholds
            if threshold.aqi_category == prediction.aqi_category
        ]
        
        if not applicable_thresholds:
            logger.debug(f"No action thresholds for AQI category: {prediction.aqi_category.value}")
            return actions
        
        # Create control actions from thresholds
        for threshold in applicable_thresholds:
            # Check if device is available
            if threshold.device_id not in self.devices:
                logger.warning(f"Device {threshold.device_id} not found")
                continue
            
            device = self.devices[threshold.device_id]
            if not device.config.enabled or device.status != DeviceStatus.ONLINE:
                logger.debug(f"Device {threshold.device_id} not available")
                continue
            
            # Create control action
            action = ControlAction(
                action_type=threshold.action_type,
                device_id=threshold.device_id,
                parameters=threshold.parameters.copy(),
                priority=threshold.priority,
                trigger_prediction=prediction,
                execution_time=datetime.now()
            )
            
            actions.append(action)
        
        # Sort actions by priority (lower number = higher priority)
        actions.sort(key=lambda x: x.priority)
        
        logger.info(f"Generated {len(actions)} control actions for AQI {prediction.aqi_value:.1f} ({prediction.aqi_category.value})")
        return actions
    
    def execute_action(self, action: ControlAction, prediction: Prediction) -> bool:
        """
        Execute a control action immediately.
        
        Args:
            action: ControlAction to execute
            prediction: Prediction that triggered the action
            
        Returns:
            True if action executed successfully, False otherwise
            
        Implements Requirements 4.2, 4.3
        """
        try:
            # Check if device exists and is available
            if action.device_id not in self.devices:
                raise ControlError(f"Device {action.device_id} not found", device_id=action.device_id)
            
            device = self.devices[action.device_id]
            
            # Execute action on device
            success = device.execute_action(action)
            
            # Log action execution
            self._log_action_execution(action, prediction, success)
            
            if success:
                logger.info(f"Successfully executed {action.action_type.value} on {action.device_id}")
            else:
                logger.error(f"Failed to execute {action.action_type.value} on {action.device_id}")
            
            return success
            
        except Exception as e:
            handle_control_failure(action.device_id, action.action_type.value, e, logger)
            self._log_action_execution(action, prediction, False, str(e))
            return False
    
    def queue_action(self, action: ControlAction) -> None:
        """
        Queue a control action for execution.
        
        Args:
            action: ControlAction to queue
        """
        # Use priority as queue priority (lower number = higher priority)
        self.action_queue.put((action.priority, datetime.now(), action))
        logger.debug(f"Queued action {action.action_type.value} for device {action.device_id} with priority {action.priority}")
    
    def _action_executor_loop(self) -> None:
        """Background loop for executing queued actions."""
        while self.is_running:
            try:
                # Get next action from queue (blocks for up to 1 second)
                priority, queued_time, action = self.action_queue.get(timeout=1.0)
                
                # Execute the action
                self.execute_action(action, action.trigger_prediction)
                
                # Mark task as done
                self.action_queue.task_done()
                
            except Empty:
                # No actions in queue, continue
                continue
            except Exception as e:
                logger.error(f"Error in action executor loop: {e}")
                time.sleep(1.0)
    
    def _log_action_execution(self, action: ControlAction, prediction: Prediction, 
                            success: bool, error_message: Optional[str] = None) -> None:
        """
        Log action execution for history and analysis.
        
        Args:
            action: The executed action
            prediction: The triggering prediction
            success: Whether execution was successful
            error_message: Error message if execution failed
            
        Implements Requirement 4.3
        """
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'action_type': action.action_type.value,
            'device_id': action.device_id,
            'parameters': action.parameters,
            'priority': action.priority,
            'success': success,
            'error_message': error_message,
            'trigger_prediction': {
                'aqi_value': prediction.aqi_value,
                'aqi_category': prediction.aqi_category.value,
                'confidence': prediction.confidence,
                'forecast_horizon': prediction.forecast_horizon
            }
        }
        
        self.action_log.append(log_entry)
        
        # Keep only recent history (last 1000 actions)
        if len(self.action_log) > 1000:
            self.action_log = self.action_log[-1000:]
    
    def configure_thresholds(self, thresholds: List[ActionThreshold]) -> None:
        """
        Configure action thresholds.
        
        Args:
            thresholds: List of ActionThreshold objects
            
        Implements Requirement 4.4
        """
        self.action_thresholds = thresholds
        logger.info(f"Updated action thresholds: {len(thresholds)} thresholds configured")
    
    def prioritize_actions(self, actions: List[ControlAction]) -> List[ControlAction]:
        """
        Prioritize actions based on severity and device availability.
        
        Args:
            actions: List of actions to prioritize
            
        Returns:
            Prioritized list of actions
            
        Implements Requirement 4.5
        """
        # Sort by priority (lower number = higher priority), then by AQI value
        prioritized = sorted(
            actions,
            key=lambda x: (x.priority, -x.trigger_prediction.aqi_value)
        )
        
        # Filter out actions for unavailable devices
        available_actions = []
        for action in prioritized:
            if action.device_id in self.devices:
                device = self.devices[action.device_id]
                if device.config.enabled and device.status == DeviceStatus.ONLINE:
                    available_actions.append(action)
                else:
                    logger.debug(f"Skipping action for unavailable device: {action.device_id}")
        
        return available_actions
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        device_statuses = {
            device_id: device.get_status()
            for device_id, device in self.devices.items()
        }
        
        return {
            'is_running': self.is_running,
            'device_count': len(self.devices),
            'online_devices': sum(1 for d in self.devices.values() if d.status == DeviceStatus.ONLINE),
            'threshold_count': len(self.action_thresholds),
            'queued_actions': self.action_queue.qsize(),
            'total_actions_executed': len(self.action_log),
            'devices': device_statuses
        }
    
    def get_action_history(self, hours_back: int = 24) -> List[Dict[str, Any]]:
        """
        Get action execution history.
        
        Args:
            hours_back: Hours of history to retrieve
            
        Returns:
            List of action log entries
        """
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        recent_actions = [
            entry for entry in self.action_log
            if datetime.fromisoformat(entry['timestamp']) >= cutoff_time
        ]
        
        return recent_actions
    
    def add_device(self, config: DeviceConfig) -> bool:
        """
        Add a new control device.
        
        Args:
            config: Device configuration
            
        Returns:
            True if device added successfully
        """
        if config.device_id in self.devices:
            logger.warning(f"Device {config.device_id} already exists")
            return False
        
        device = DeviceInterface(config)
        self.devices[config.device_id] = device
        
        # Connect if system is running
        if self.is_running:
            device.connect()
        
        logger.info(f"Added device: {config.device_id} ({config.device_type})")
        return True
    
    def remove_device(self, device_id: str) -> bool:
        """
        Remove a control device.
        
        Args:
            device_id: ID of device to remove
            
        Returns:
            True if device removed successfully
        """
        if device_id not in self.devices:
            logger.warning(f"Device {device_id} not found")
            return False
        
        device = self.devices[device_id]
        device.disconnect()
        del self.devices[device_id]
        
        logger.info(f"Removed device: {device_id}")
        return True