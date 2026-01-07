"""
Real-time Data Processing Pipeline for Air Quality System.

This module implements high-performance real-time data processing with
strict latency requirements for sensor data and prediction updates.
"""

import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any, Deque
from collections import deque
from dataclasses import dataclass
from queue import Queue, PriorityQueue, Empty
from enum import Enum
import statistics

from .models import SensorReading, Prediction
from .utils import get_logger, DataProcessingError

logger = get_logger(__name__)


class ProcessingPriority(Enum):
    """Processing priority levels."""
    CRITICAL = 1
    HIGH = 2
    NORMAL = 3
    LOW = 4


@dataclass
class ProcessingTask:
    """Represents a data processing task."""
    priority: ProcessingPriority
    timestamp: datetime
    task_type: str
    data: Any
    callback: Optional[Callable] = None
    timeout_seconds: float = 5.0


@dataclass
class LatencyMetrics:
    """Latency performance metrics."""
    sensor_processing_ms: float
    prediction_update_ms: float
    total_pipeline_ms: float
    queue_wait_ms: float
    processing_ms: float


class SlidingWindow:
    """
    Sliding window data structure for maintaining recent sensor data.
    
    Implements Requirement 6.3: Sliding window for 168 hours of sensor data
    """
    
    def __init__(self, window_hours: int = 168):
        """
        Initialize sliding window.
        
        Args:
            window_hours: Size of window in hours (default: 168 = 7 days)
        """
        self.window_duration = timedelta(hours=window_hours)
        self.data: Deque[SensorReading] = deque()
        self.lock = threading.RLock()
        
        logger.debug(f"Initialized sliding window for {window_hours} hours")
    
    def add_reading(self, reading: SensorReading) -> None:
        """
        Add a new sensor reading to the window.
        
        Args:
            reading: SensorReading to add
        """
        with self.lock:
            self.data.append(reading)
            self._cleanup_old_data()
    
    def _cleanup_old_data(self) -> None:
        """Remove data older than the window duration."""
        cutoff_time = datetime.now() - self.window_duration
        
        while self.data and self.data[0].timestamp < cutoff_time:
            self.data.popleft()
    
    def get_recent_data(self, hours_back: int = 24) -> List[SensorReading]:
        """
        Get recent data from the window.
        
        Args:
            hours_back: Hours of data to retrieve
            
        Returns:
            List of recent sensor readings
        """
        with self.lock:
            cutoff_time = datetime.now() - timedelta(hours=hours_back)
            return [reading for reading in self.data if reading.timestamp >= cutoff_time]
    
    def get_window_size(self) -> int:
        """Get current number of readings in window."""
        with self.lock:
            return len(self.data)
    
    def get_oldest_timestamp(self) -> Optional[datetime]:
        """Get timestamp of oldest data in window."""
        with self.lock:
            return self.data[0].timestamp if self.data else None
    
    def get_latest_timestamp(self) -> Optional[datetime]:
        """Get timestamp of latest data in window."""
        with self.lock:
            return self.data[-1].timestamp if self.data else None


class RealTimeProcessor:
    """
    Real-time data processing pipeline with strict latency requirements.
    
    Implements Requirements:
    - 6.1: <1 second sensor data processing latency
    - 6.2: <5 second prediction update capability
    - 6.3: Sliding window for 168 hours of sensor data
    - 6.4: Data buffering for sensor communication failures
    - 6.5: Priority-based processing during high system load
    """
    
    def __init__(self, max_queue_size: int = 10000):
        """
        Initialize the real-time processor.
        
        Args:
            max_queue_size: Maximum size of processing queues
        """
        self.max_queue_size = max_queue_size
        
        # Processing queues
        self.sensor_queue: PriorityQueue = PriorityQueue(maxsize=max_queue_size)
        self.prediction_queue: PriorityQueue = PriorityQueue(maxsize=max_queue_size)
        
        # Data storage
        self.sliding_window = SlidingWindow(window_hours=168)
        self.data_buffer: Queue = Queue(maxsize=max_queue_size)
        
        # Processing threads
        self.is_running = False
        self.sensor_processor_thread: Optional[threading.Thread] = None
        self.prediction_processor_thread: Optional[threading.Thread] = None
        self.buffer_manager_thread: Optional[threading.Thread] = None
        
        # Performance metrics
        self.latency_history: List[LatencyMetrics] = []
        self.processing_stats = {
            'sensor_readings_processed': 0,
            'predictions_generated': 0,
            'queue_overflows': 0,
            'processing_errors': 0,
            'average_sensor_latency_ms': 0.0,
            'average_prediction_latency_ms': 0.0
        }
        
        # Callbacks
        self.sensor_callbacks: List[Callable[[SensorReading], None]] = []
        self.prediction_callbacks: List[Callable[[Prediction], None]] = []
        
        logger.info("RealTimeProcessor initialized")
    
    def start_processing(self) -> None:
        """Start the real-time processing pipeline."""
        if self.is_running:
            logger.warning("Real-time processor is already running")
            return
        
        self.is_running = True
        
        # Start processing threads
        self.sensor_processor_thread = threading.Thread(
            target=self._sensor_processing_loop,
            daemon=True,
            name="SensorProcessor"
        )
        
        self.prediction_processor_thread = threading.Thread(
            target=self._prediction_processing_loop,
            daemon=True,
            name="PredictionProcessor"
        )
        
        self.buffer_manager_thread = threading.Thread(
            target=self._buffer_management_loop,
            daemon=True,
            name="BufferManager"
        )
        
        self.sensor_processor_thread.start()
        self.prediction_processor_thread.start()
        self.buffer_manager_thread.start()
        
        logger.info("Real-time processing pipeline started")
    
    def stop_processing(self) -> None:
        """Stop the real-time processing pipeline."""
        self.is_running = False
        
        # Wait for threads to finish
        threads = [
            self.sensor_processor_thread,
            self.prediction_processor_thread,
            self.buffer_manager_thread
        ]
        
        for thread in threads:
            if thread and thread.is_alive():
                thread.join(timeout=5.0)
        
        logger.info("Real-time processing pipeline stopped")
    
    def process_sensor_data(self, reading: SensorReading, 
                           priority: ProcessingPriority = ProcessingPriority.NORMAL) -> bool:
        """
        Queue sensor data for real-time processing.
        
        Args:
            reading: SensorReading to process
            priority: Processing priority
            
        Returns:
            True if queued successfully, False if queue is full
            
        Implements Requirement 6.1: <1 second sensor data processing latency
        """
        try:
            task = ProcessingTask(
                priority=priority,
                timestamp=datetime.now(),
                task_type="sensor_reading",
                data=reading,
                timeout_seconds=1.0  # 1 second timeout for sensor processing
            )
            
            # Use priority value as queue priority (lower number = higher priority)
            self.sensor_queue.put_nowait((priority.value, task.timestamp, task))
            
            logger.debug(f"Queued sensor reading for processing (priority: {priority.name})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to queue sensor data: {e}")
            self.processing_stats['queue_overflows'] += 1
            return False
    
    def request_prediction_update(self, sensor_data: SensorReading,
                                 priority: ProcessingPriority = ProcessingPriority.HIGH) -> bool:
        """
        Request a prediction update based on new sensor data.
        
        Args:
            sensor_data: Latest sensor data
            priority: Processing priority
            
        Returns:
            True if queued successfully, False if queue is full
            
        Implements Requirement 6.2: <5 second prediction update capability
        """
        try:
            task = ProcessingTask(
                priority=priority,
                timestamp=datetime.now(),
                task_type="prediction_update",
                data=sensor_data,
                timeout_seconds=5.0  # 5 second timeout for prediction updates
            )
            
            self.prediction_queue.put_nowait((priority.value, task.timestamp, task))
            
            logger.debug(f"Queued prediction update (priority: {priority.name})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to queue prediction update: {e}")
            self.processing_stats['queue_overflows'] += 1
            return False
    
    def _sensor_processing_loop(self) -> None:
        """
        Main sensor data processing loop.
        
        Implements Requirement 6.1: <1 second processing latency
        """
        while self.is_running:
            try:
                # Get next task from queue (blocks for up to 0.1 seconds)
                priority, queued_time, task = self.sensor_queue.get(timeout=0.1)
                
                start_time = time.perf_counter()
                
                # Check if task has timed out
                processing_delay = (datetime.now() - task.timestamp).total_seconds()
                if processing_delay > task.timeout_seconds:
                    logger.warning(f"Sensor processing task timed out after {processing_delay:.3f}s")
                    continue
                
                # Process sensor reading
                self._process_sensor_reading(task.data)
                
                # Calculate latency
                processing_time = (time.perf_counter() - start_time) * 1000  # Convert to ms
                queue_wait_time = (start_time - queued_time.timestamp()) * 1000
                
                # Update statistics
                self.processing_stats['sensor_readings_processed'] += 1
                self._update_latency_stats('sensor', processing_time, queue_wait_time)
                
                # Check latency requirement
                if processing_time > 1000:  # 1 second = 1000ms
                    logger.warning(f"Sensor processing exceeded 1s latency: {processing_time:.1f}ms")
                
                # Mark task as done
                self.sensor_queue.task_done()
                
            except Empty:
                # No tasks in queue, continue
                continue
            except Exception as e:
                logger.error(f"Error in sensor processing loop: {e}")
                self.processing_stats['processing_errors'] += 1
    
    def _prediction_processing_loop(self) -> None:
        """
        Main prediction processing loop.
        
        Implements Requirement 6.2: <5 second prediction updates
        """
        while self.is_running:
            try:
                # Get next task from queue
                priority, queued_time, task = self.prediction_queue.get(timeout=0.1)
                
                start_time = time.perf_counter()
                
                # Check if task has timed out
                processing_delay = (datetime.now() - task.timestamp).total_seconds()
                if processing_delay > task.timeout_seconds:
                    logger.warning(f"Prediction task timed out after {processing_delay:.3f}s")
                    continue
                
                # Process prediction update
                prediction = self._process_prediction_update(task.data)
                
                # Calculate latency
                processing_time = (time.perf_counter() - start_time) * 1000
                queue_wait_time = (start_time - queued_time.timestamp()) * 1000
                
                # Update statistics
                if prediction:
                    self.processing_stats['predictions_generated'] += 1
                    self._update_latency_stats('prediction', processing_time, queue_wait_time)
                    
                    # Notify callbacks
                    for callback in self.prediction_callbacks:
                        try:
                            callback(prediction)
                        except Exception as e:
                            logger.error(f"Prediction callback failed: {e}")
                
                # Check latency requirement
                if processing_time > 5000:  # 5 seconds = 5000ms
                    logger.warning(f"Prediction processing exceeded 5s latency: {processing_time:.1f}ms")
                
                # Mark task as done
                self.prediction_queue.task_done()
                
            except Empty:
                continue
            except Exception as e:
                logger.error(f"Error in prediction processing loop: {e}")
                self.processing_stats['processing_errors'] += 1
    
    def _buffer_management_loop(self) -> None:
        """
        Buffer management loop for handling communication failures.
        
        Implements Requirement 6.4: Data buffering for sensor communication failures
        """
        while self.is_running:
            try:
                # Process buffered data
                self._process_buffered_data()
                
                # Clean up old buffer entries
                self._cleanup_buffer()
                
                # Sleep for a short interval
                time.sleep(1.0)
                
            except Exception as e:
                logger.error(f"Error in buffer management loop: {e}")
                time.sleep(5.0)
    
    def _process_sensor_reading(self, reading: SensorReading) -> None:
        """
        Process a single sensor reading.
        
        Args:
            reading: SensorReading to process
        """
        # Add to sliding window
        self.sliding_window.add_reading(reading)
        
        # Validate reading
        if not reading.is_valid():
            logger.warning("Invalid sensor reading received")
            return
        
        # Notify callbacks
        for callback in self.sensor_callbacks:
            try:
                callback(reading)
            except Exception as e:
                logger.error(f"Sensor callback failed: {e}")
        
        # Automatically request prediction update for significant changes
        if self._should_trigger_prediction_update(reading):
            self.request_prediction_update(reading, ProcessingPriority.HIGH)
    
    def _process_prediction_update(self, sensor_data: SensorReading) -> Optional[Prediction]:
        """
        Process a prediction update request.
        
        Args:
            sensor_data: Latest sensor data
            
        Returns:
            Generated prediction or None if failed
        """
        try:
            # This would normally call the AQI predictor
            # For now, return a simple prediction based on sensor data
            from .models import AQICategory, aqi_value_to_category
            
            # Simple AQI calculation
            aqi_value = max(
                sensor_data.pm25 * 2.0,
                sensor_data.pm10 * 1.5,
                sensor_data.o3 * 1.2
            )
            
            prediction = Prediction(
                timestamp=datetime.now(),
                forecast_horizon=1,
                aqi_value=aqi_value,
                aqi_category=aqi_value_to_category(aqi_value),
                confidence=0.8,
                contributing_factors=self._identify_contributing_factors(sensor_data)
            )
            
            return prediction
            
        except Exception as e:
            logger.error(f"Prediction update failed: {e}")
            return None
    
    def _should_trigger_prediction_update(self, reading: SensorReading) -> bool:
        """
        Determine if a sensor reading should trigger a prediction update.
        
        Args:
            reading: Latest sensor reading
            
        Returns:
            True if prediction update should be triggered
        """
        # Trigger update for high pollution levels
        if reading.pm25 > 35 or reading.pm10 > 50 or reading.o3 > 70:
            return True
        
        # Trigger update for significant changes from recent readings
        recent_data = self.sliding_window.get_recent_data(hours_back=1)
        if len(recent_data) > 5:
            recent_pm25 = [r.pm25 for r in recent_data[-5:]]
            avg_pm25 = sum(recent_pm25) / len(recent_pm25)
            
            if abs(reading.pm25 - avg_pm25) > 10:  # 10 μg/m³ change
                return True
        
        return False
    
    def _identify_contributing_factors(self, reading: SensorReading) -> List[str]:
        """Identify contributing factors for prediction."""
        factors = []
        
        if reading.pm25 > 35:
            factors.append("High PM2.5")
        if reading.pm10 > 50:
            factors.append("High PM10")
        if reading.o3 > 70:
            factors.append("High Ozone")
        if reading.no2 > 40:
            factors.append("High NO2")
        if reading.wind_speed < 1:
            factors.append("Low Wind Speed")
        if reading.humidity > 80:
            factors.append("High Humidity")
        
        return factors if factors else ["Normal conditions"]
    
    def _process_buffered_data(self) -> None:
        """Process data from the buffer."""
        processed_count = 0
        
        try:
            while not self.data_buffer.empty() and processed_count < 10:
                buffered_item = self.data_buffer.get_nowait()
                
                # Process buffered sensor reading
                if isinstance(buffered_item, SensorReading):
                    self.process_sensor_data(buffered_item, ProcessingPriority.LOW)
                    processed_count += 1
                
        except Empty:
            pass
        except Exception as e:
            logger.error(f"Error processing buffered data: {e}")
    
    def _cleanup_buffer(self) -> None:
        """Clean up old entries from the buffer."""
        # This is a simplified cleanup - in practice, you'd remove old entries
        # based on timestamps or other criteria
        pass
    
    def _update_latency_stats(self, processing_type: str, processing_time_ms: float, 
                            queue_wait_ms: float) -> None:
        """Update latency statistics."""
        if processing_type == 'sensor':
            # Update running average for sensor processing
            current_avg = self.processing_stats['average_sensor_latency_ms']
            count = self.processing_stats['sensor_readings_processed']
            new_avg = ((current_avg * (count - 1)) + processing_time_ms) / count
            self.processing_stats['average_sensor_latency_ms'] = new_avg
            
        elif processing_type == 'prediction':
            # Update running average for prediction processing
            current_avg = self.processing_stats['average_prediction_latency_ms']
            count = self.processing_stats['predictions_generated']
            new_avg = ((current_avg * (count - 1)) + processing_time_ms) / count
            self.processing_stats['average_prediction_latency_ms'] = new_avg
        
        # Store detailed latency metrics
        latency_metric = LatencyMetrics(
            sensor_processing_ms=processing_time_ms if processing_type == 'sensor' else 0,
            prediction_update_ms=processing_time_ms if processing_type == 'prediction' else 0,
            total_pipeline_ms=processing_time_ms + queue_wait_ms,
            queue_wait_ms=queue_wait_ms,
            processing_ms=processing_time_ms
        )
        
        self.latency_history.append(latency_metric)
        
        # Keep only recent history (last 1000 entries)
        if len(self.latency_history) > 1000:
            self.latency_history = self.latency_history[-1000:]
    
    def add_sensor_callback(self, callback: Callable[[SensorReading], None]) -> None:
        """Add callback for sensor data processing."""
        self.sensor_callbacks.append(callback)
        logger.debug("Added sensor processing callback")
    
    def add_prediction_callback(self, callback: Callable[[Prediction], None]) -> None:
        """Add callback for prediction updates."""
        self.prediction_callbacks.append(callback)
        logger.debug("Added prediction callback")
    
    def buffer_sensor_data(self, reading: SensorReading) -> bool:
        """
        Buffer sensor data for later processing (used during communication failures).
        
        Args:
            reading: SensorReading to buffer
            
        Returns:
            True if buffered successfully
            
        Implements Requirement 6.4: Data buffering for sensor communication failures
        """
        try:
            self.data_buffer.put_nowait(reading)
            logger.debug("Buffered sensor reading for later processing")
            return True
        except Exception as e:
            logger.error(f"Failed to buffer sensor data: {e}")
            return False
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get current processing statistics."""
        return {
            **self.processing_stats,
            'queue_sizes': {
                'sensor_queue': self.sensor_queue.qsize(),
                'prediction_queue': self.prediction_queue.qsize(),
                'data_buffer': self.data_buffer.qsize()
            },
            'sliding_window_size': self.sliding_window.get_window_size(),
            'is_running': self.is_running,
            'latency_history_size': len(self.latency_history)
        }
    
    def get_latency_analysis(self) -> Dict[str, Any]:
        """Get latency performance analysis."""
        if not self.latency_history:
            return {'error': 'No latency data available'}
        
        recent_metrics = self.latency_history[-100:]  # Last 100 measurements
        
        sensor_latencies = [m.sensor_processing_ms for m in recent_metrics if m.sensor_processing_ms > 0]
        prediction_latencies = [m.prediction_update_ms for m in recent_metrics if m.prediction_update_ms > 0]
        
        analysis = {
            'sensor_processing': {
                'count': len(sensor_latencies),
                'average_ms': statistics.mean(sensor_latencies) if sensor_latencies else 0,
                'median_ms': statistics.median(sensor_latencies) if sensor_latencies else 0,
                'max_ms': max(sensor_latencies) if sensor_latencies else 0,
                'sla_violations': len([l for l in sensor_latencies if l > 1000])  # >1 second
            },
            'prediction_processing': {
                'count': len(prediction_latencies),
                'average_ms': statistics.mean(prediction_latencies) if prediction_latencies else 0,
                'median_ms': statistics.median(prediction_latencies) if prediction_latencies else 0,
                'max_ms': max(prediction_latencies) if prediction_latencies else 0,
                'sla_violations': len([l for l in prediction_latencies if l > 5000])  # >5 seconds
            }
        }
        
        return analysis
    
    def get_sliding_window_info(self) -> Dict[str, Any]:
        """Get information about the sliding window."""
        return {
            'total_readings': self.sliding_window.get_window_size(),
            'oldest_timestamp': self.sliding_window.get_oldest_timestamp().isoformat() if self.sliding_window.get_oldest_timestamp() else None,
            'latest_timestamp': self.sliding_window.get_latest_timestamp().isoformat() if self.sliding_window.get_latest_timestamp() else None,
            'window_hours': 168,
            'recent_1h_count': len(self.sliding_window.get_recent_data(1)),
            'recent_24h_count': len(self.sliding_window.get_recent_data(24))
        }