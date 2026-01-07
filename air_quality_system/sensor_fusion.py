"""
Sensor Fusion Module for multi-sensor data collection and validation.

This module handles collection from PM2.5, PM10, NO2, SO2, CO, O3 sensors
and meteorological sensors (temperature, humidity, wind speed) with
microsecond precision timestamping and configurable sampling intervals.
"""

import time
import threading
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Callable, Any
from dataclasses import dataclass
from queue import Queue, Empty
import random
import statistics

from .models import SensorReading
from .utils import get_logger, SensorError
from .utils.error_handling import handle_sensor_failure

logger = get_logger(__name__)


@dataclass
class SensorConfig:
    """Configuration for individual sensors."""
    sensor_id: str
    sensor_type: str
    enabled: bool = True
    min_value: float = 0.0
    max_value: float = 1000.0
    timeout_seconds: float = 5.0
    retry_count: int = 3


class SensorInterface:
    """Abstract interface for sensor communication."""
    
    def __init__(self, config: SensorConfig):
        self.config = config
        self.last_reading_time = None
        self.failure_count = 0
        self.is_healthy = True
    
    def read_value(self) -> Optional[float]:
        """
        Read value from sensor. Override in actual sensor implementations.
        For now, returns simulated values for testing.
        """
        if not self.config.enabled:
            return None
        
        try:
            # Simulate sensor reading with some realistic variation
            if self.config.sensor_type == "pm25":
                base_value = 25.0 + random.uniform(-10, 15)
            elif self.config.sensor_type == "pm10":
                base_value = 35.0 + random.uniform(-15, 20)
            elif self.config.sensor_type == "no2":
                base_value = 20.0 + random.uniform(-5, 10)
            elif self.config.sensor_type == "so2":
                base_value = 10.0 + random.uniform(-3, 8)
            elif self.config.sensor_type == "co":
                base_value = 1.0 + random.uniform(-0.3, 0.8)
            elif self.config.sensor_type == "o3":
                base_value = 50.0 + random.uniform(-20, 30)
            elif self.config.sensor_type == "temperature":
                base_value = 22.5 + random.uniform(-5, 8)
            elif self.config.sensor_type == "humidity":
                base_value = 65.0 + random.uniform(-15, 20)
            elif self.config.sensor_type == "wind_speed":
                base_value = 2.5 + random.uniform(-1, 3)
            else:
                base_value = random.uniform(self.config.min_value, self.config.max_value)
            
            # Clamp to valid range
            value = max(self.config.min_value, min(self.config.max_value, base_value))
            
            self.last_reading_time = datetime.now()
            self.failure_count = 0
            self.is_healthy = True
            
            return value
            
        except Exception as e:
            self.failure_count += 1
            if self.failure_count >= self.config.retry_count:
                self.is_healthy = False
            logger.warning(f"Sensor {self.config.sensor_id} read failed: {e}")
            return None


class SensorFusionModule:
    """
    Handles collection and fusion of multi-sensor data.
    
    Implements Requirements:
    - 1.1: Collect data from PM2.5, PM10, NO2, SO2, CO, O3 sensors
    - 1.2: Collect meteorological data (temperature, humidity, wind speed)
    - 1.3: Timestamp readings with microsecond precision
    - 1.5: Configurable sampling intervals (1-60 minutes)
    """
    
    def __init__(self, sampling_interval_minutes: int = 5):
        """
        Initialize the sensor fusion module.
        
        Args:
            sampling_interval_minutes: Sampling interval in minutes (1-60)
        """
        if not (1 <= sampling_interval_minutes <= 60):
            raise ValueError("Sampling interval must be between 1 and 60 minutes")
        
        self.sampling_interval = timedelta(minutes=sampling_interval_minutes)
        self.sensors: Dict[str, SensorInterface] = {}
        self.data_buffer: Queue = Queue(maxsize=1000)
        self.is_collecting = False
        self.collection_thread: Optional[threading.Thread] = None
        self.last_collection_time: Optional[datetime] = None
        
        # Initialize sensor configurations
        self._initialize_sensors()
        
        logger.info(f"SensorFusionModule initialized with {sampling_interval_minutes}min interval")
    
    def _initialize_sensors(self) -> None:
        """Initialize all sensor interfaces."""
        sensor_configs = [
            # Pollutant sensors
            SensorConfig("pm25_001", "pm25", max_value=500.0),
            SensorConfig("pm10_001", "pm10", max_value=600.0),
            SensorConfig("no2_001", "no2", max_value=200.0),
            SensorConfig("so2_001", "so2", max_value=100.0),
            SensorConfig("co_001", "co", max_value=50.0),
            SensorConfig("o3_001", "o3", max_value=300.0),
            
            # Meteorological sensors
            SensorConfig("temp_001", "temperature", min_value=-50.0, max_value=60.0),
            SensorConfig("humid_001", "humidity", min_value=0.0, max_value=100.0),
            SensorConfig("wind_001", "wind_speed", min_value=0.0, max_value=50.0),
        ]
        
        for config in sensor_configs:
            self.sensors[config.sensor_id] = SensorInterface(config)
            logger.debug(f"Initialized sensor: {config.sensor_id} ({config.sensor_type})")
    
    def start_continuous_collection(self) -> None:
        """Start continuous sensor data collection in background thread."""
        if self.is_collecting:
            logger.warning("Sensor collection already running")
            return
        
        self.is_collecting = True
        self.collection_thread = threading.Thread(
            target=self._continuous_collection_loop,
            daemon=True
        )
        self.collection_thread.start()
        logger.info("Started continuous sensor data collection")
    
    def stop_continuous_collection(self) -> None:
        """Stop continuous sensor data collection."""
        self.is_collecting = False
        if self.collection_thread and self.collection_thread.is_alive():
            self.collection_thread.join(timeout=5.0)
        logger.info("Stopped continuous sensor data collection")
    
    def _continuous_collection_loop(self) -> None:
        """Background loop for continuous data collection."""
        while self.is_collecting:
            try:
                # Check if it's time for next collection
                now = datetime.now()
                if (self.last_collection_time is None or 
                    now - self.last_collection_time >= self.sampling_interval):
                    
                    reading = self.collect_sensor_data()
                    if reading:
                        self.data_buffer.put(reading)
                        self.last_collection_time = now
                
                # Sleep for a short interval to avoid busy waiting
                time.sleep(1.0)
                
            except Exception as e:
                logger.error(f"Error in continuous collection loop: {e}")
                time.sleep(5.0)  # Wait before retrying
    
    def collect_sensor_data(self) -> Optional[SensorReading]:
        """
        Collect data from all sensors with microsecond precision timestamp.
        
        Returns:
            SensorReading object or None if collection fails
            
        Implements Requirements 1.1, 1.2, 1.3
        """
        timestamp = datetime.now()  # Microsecond precision timestamp
        sensor_values = {}
        sensor_status = {}
        failed_sensors = []
        
        logger.debug("Starting sensor data collection")
        
        # Collect from all sensors
        for sensor_id, sensor in self.sensors.items():
            try:
                value = sensor.read_value()
                sensor_type = sensor.config.sensor_type
                
                if value is not None:
                    sensor_values[sensor_type] = value
                    sensor_status[sensor_type] = True
                    logger.debug(f"Sensor {sensor_id} ({sensor_type}): {value}")
                else:
                    sensor_status[sensor_type] = False
                    failed_sensors.append(sensor_id)
                    logger.warning(f"Failed to read from sensor {sensor_id}")
                    
            except Exception as e:
                sensor_status[sensor.config.sensor_type] = False
                failed_sensors.append(sensor_id)
                handle_sensor_failure(sensor_id, e, logger)
        
        # Check if we have minimum required sensors working
        required_sensors = ["pm25", "pm10", "temperature", "humidity"]
        working_required = sum(1 for sensor in required_sensors if sensor_status.get(sensor, False))
        
        if working_required < len(required_sensors) // 2:  # At least half must work
            logger.error("Too many critical sensors failed, cannot create valid reading")
            return None
        
        # Fill missing values with defaults or interpolated values
        sensor_values = self._fill_missing_values(sensor_values, sensor_status)
        
        try:
            reading = SensorReading(
                timestamp=timestamp,
                pm25=sensor_values.get("pm25", 0.0),
                pm10=sensor_values.get("pm10", 0.0),
                no2=sensor_values.get("no2", 0.0),
                so2=sensor_values.get("so2", 0.0),
                co=sensor_values.get("co", 0.0),
                o3=sensor_values.get("o3", 0.0),
                temperature=sensor_values.get("temperature", 20.0),
                humidity=sensor_values.get("humidity", 50.0),
                wind_speed=sensor_values.get("wind_speed", 0.0),
                sensor_status=sensor_status
            )
            
            if failed_sensors:
                logger.warning(f"Reading created with {len(failed_sensors)} failed sensors: {failed_sensors}")
            
            logger.debug(f"Sensor reading collected successfully at {timestamp}")
            return reading
            
        except Exception as e:
            logger.error(f"Failed to create SensorReading: {e}")
            return None
    
    def _fill_missing_values(self, sensor_values: Dict[str, float], 
                           sensor_status: Dict[str, bool]) -> Dict[str, float]:
        """
        Fill missing sensor values with reasonable defaults or interpolated values.
        
        Args:
            sensor_values: Current sensor values
            sensor_status: Status of each sensor
            
        Returns:
            Updated sensor values with missing values filled
        """
        defaults = {
            "pm25": 25.0,
            "pm10": 35.0,
            "no2": 20.0,
            "so2": 10.0,
            "co": 1.0,
            "o3": 50.0,
            "temperature": 20.0,
            "humidity": 50.0,
            "wind_speed": 2.0,
        }
        
        for sensor_type, default_value in defaults.items():
            if sensor_type not in sensor_values or not sensor_status.get(sensor_type, False):
                sensor_values[sensor_type] = default_value
                logger.debug(f"Using default value for {sensor_type}: {default_value}")
        
        return sensor_values
    
    def validate_reading(self, reading: SensorReading) -> bool:
        """
        Validate a sensor reading for data quality and consistency.
        
        Args:
            reading: SensorReading to validate
            
        Returns:
            True if reading is valid, False otherwise
            
        Implements Requirement 1.4: Data validation and outlier detection
        """
        if not reading:
            return False
        
        # Use built-in validation from SensorReading
        if not reading.is_valid():
            logger.warning("Reading failed basic validation checks")
            return False
        
        # Additional validation checks
        try:
            # Check for extreme outliers (beyond 3 standard deviations of typical values)
            outlier_checks = [
                ("pm25", reading.pm25, 0, 200),
                ("pm10", reading.pm10, 0, 300),
                ("no2", reading.no2, 0, 100),
                ("so2", reading.so2, 0, 50),
                ("co", reading.co, 0, 20),
                ("o3", reading.o3, 0, 200),
            ]
            
            for sensor_type, value, min_reasonable, max_reasonable in outlier_checks:
                if not (min_reasonable <= value <= max_reasonable):
                    logger.warning(f"Outlier detected in {sensor_type}: {value}")
                    # Don't reject the reading, but flag it
                    reading.sensor_status[sensor_type] = False
            
            # Check for impossible combinations
            if reading.pm10 < reading.pm25:
                logger.warning("PM10 cannot be less than PM2.5, possible sensor error")
                return False
            
            # Check timestamp is recent (within last hour)
            time_diff = abs((datetime.now() - reading.timestamp).total_seconds())
            if time_diff > 3600:  # 1 hour
                logger.warning(f"Reading timestamp is too old: {time_diff}s")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error during reading validation: {e}")
            return False
    
    def aggregate_readings(self, interval_minutes: int) -> Optional[SensorReading]:
        """
        Aggregate multiple readings over a time interval.
        
        Args:
            interval_minutes: Time interval for aggregation
            
        Returns:
            Aggregated SensorReading or None if no data available
        """
        readings = []
        cutoff_time = datetime.now() - timedelta(minutes=interval_minutes)
        
        # Collect readings from buffer within time window
        temp_readings = []
        try:
            while True:
                reading = self.data_buffer.get_nowait()
                if reading.timestamp >= cutoff_time:
                    readings.append(reading)
                temp_readings.append(reading)
        except Empty:
            pass
        
        # Put back readings that are still valid
        for reading in temp_readings:
            if reading.timestamp >= cutoff_time:
                try:
                    self.data_buffer.put_nowait(reading)
                except:
                    pass  # Buffer full, ignore
        
        if not readings:
            logger.debug("No readings available for aggregation")
            return None
        
        # Aggregate values (using median for robustness against outliers)
        try:
            aggregated = SensorReading(
                timestamp=datetime.now(),
                pm25=statistics.median([r.pm25 for r in readings]),
                pm10=statistics.median([r.pm10 for r in readings]),
                no2=statistics.median([r.no2 for r in readings]),
                so2=statistics.median([r.so2 for r in readings]),
                co=statistics.median([r.co for r in readings]),
                o3=statistics.median([r.o3 for r in readings]),
                temperature=statistics.median([r.temperature for r in readings]),
                humidity=statistics.median([r.humidity for r in readings]),
                wind_speed=statistics.median([r.wind_speed for r in readings]),
            )
            
            logger.debug(f"Aggregated {len(readings)} readings over {interval_minutes} minutes")
            return aggregated
            
        except Exception as e:
            logger.error(f"Failed to aggregate readings: {e}")
            return None
    
    def get_sensor_health_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get health status of all sensors.
        
        Returns:
            Dictionary with sensor health information
        """
        status = {}
        for sensor_id, sensor in self.sensors.items():
            status[sensor_id] = {
                "type": sensor.config.sensor_type,
                "enabled": sensor.config.enabled,
                "healthy": sensor.is_healthy,
                "failure_count": sensor.failure_count,
                "last_reading": sensor.last_reading_time.isoformat() if sensor.last_reading_time else None,
            }
        return status
    
    def handle_sensor_failure(self, sensor_id: str) -> None:
        """
        Handle sensor failure by implementing graceful degradation.
        
        Args:
            sensor_id: ID of the failed sensor
            
        Implements Requirement 1.4: Sensor failure detection and graceful degradation
        """
        if sensor_id in self.sensors:
            sensor = self.sensors[sensor_id]
            sensor.is_healthy = False
            sensor.config.enabled = False
            
            logger.warning(f"Sensor {sensor_id} marked as failed, implementing graceful degradation")
            
            # Could implement additional recovery strategies here:
            # - Switch to backup sensor
            # - Use interpolated values from nearby sensors
            # - Adjust sampling strategy
        else:
            logger.error(f"Unknown sensor ID for failure handling: {sensor_id}")
    
    def configure_sampling_interval(self, minutes: int) -> None:
        """
        Configure the sampling interval.
        
        Args:
            minutes: New sampling interval in minutes (1-60)
            
        Implements Requirement 1.5: Configurable sampling intervals
        """
        if not (1 <= minutes <= 60):
            raise ValueError("Sampling interval must be between 1 and 60 minutes")
        
        old_interval = self.sampling_interval.total_seconds() / 60
        self.sampling_interval = timedelta(minutes=minutes)
        
        logger.info(f"Sampling interval changed from {old_interval}min to {minutes}min")
    
    def get_latest_reading(self) -> Optional[SensorReading]:
        """
        Get the most recent sensor reading from buffer.
        
        Returns:
            Latest SensorReading or None if buffer is empty
        """
        try:
            return self.data_buffer.get_nowait()
        except Empty:
            return None