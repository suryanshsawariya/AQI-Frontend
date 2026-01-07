"""
Main entry point for the Air Quality Prediction and Control System.

This module provides the main application entry point and system initialization
with complete integration of all components for autonomous operation.
"""

import sys
import signal
import time
from datetime import datetime
from typing import Optional

from .utils import setup_logging, get_logger
from .models import SensorReading, Prediction
from .sensor_fusion import SensorFusionModule
from .aqi_predictor import AQIPredictor, TF_AVAILABLE
from .xai_engine import XAIEngine
from .control_system import ControlActionSystem
from .edge_controller import EdgeController
from .realtime_processor import RealTimeProcessor, ProcessingPriority
from .data_persistence import DataPersistenceManager


class AirQualitySystem:
    """
    Main system orchestrator for the Air Quality Prediction and Control System.
    
    Integrates all components for autonomous operation:
    - Sensor fusion and data collection
    - Real-time data processing
    - LSTM-based AQI prediction
    - Explainable AI for decision transparency
    - Automated control actions
    - Edge resource management
    - Data persistence and historical analysis
    """
    
    def __init__(self, edge_mode: bool = False):
        """
        Initialize the Air Quality System.
        
        Args:
            edge_mode: If True, optimize for edge device deployment
        """
        # Setup logging
        setup_logging(
            level="INFO" if not edge_mode else "WARNING",
            log_file="logs/air_quality_system.log",
            edge_mode=edge_mode
        )
        
        self.logger = get_logger(__name__)
        self.edge_mode = edge_mode
        self.running = False
        
        # Initialize system components
        self.logger.info("Initializing Air Quality System components...")
        
        try:
            # Core components
            self.sensor_fusion = SensorFusionModule(sampling_interval_minutes=5)
            self.realtime_processor = RealTimeProcessor()
            self.data_persistence = DataPersistenceManager()
            self.edge_controller = EdgeController()
            
            # AI components (may use fallbacks if dependencies not available)
            if TF_AVAILABLE:
                self.aqi_predictor = AQIPredictor()
                self.logger.info("LSTM AQI predictor initialized")
            else:
                self.aqi_predictor = None
                self.logger.warning("TensorFlow not available, using simplified predictions")
            
            self.xai_engine = XAIEngine()
            
            # Control system
            self.control_system = ControlActionSystem()
            
            # Register components with edge controller
            self._register_components()
            
            # Setup callbacks and integration
            self._setup_integration()
            
            self.logger.info("All system components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize system components: {e}")
            raise
    
    def _register_components(self) -> None:
        """Register all components with the edge controller for monitoring."""
        components = {
            'sensor_fusion': {
                'type': 'sensor_module',
                'sampling_interval': 5,
                'sensors_count': len(self.sensor_fusion.sensors)
            },
            'realtime_processor': {
                'type': 'processing_pipeline',
                'max_queue_size': self.realtime_processor.max_queue_size
            },
            'aqi_predictor': {
                'type': 'ml_model',
                'available': self.aqi_predictor is not None,
                'tensorflow_available': TF_AVAILABLE
            },
            'xai_engine': {
                'type': 'explainable_ai',
                'feature_count': len(self.xai_engine.feature_names)
            },
            'control_system': {
                'type': 'control_automation',
                'device_count': len(self.control_system.devices),
                'threshold_count': len(self.control_system.action_thresholds)
            },
            'data_persistence': {
                'type': 'database',
                'db_path': self.data_persistence.db_path
            }
        }
        
        for component_name, info in components.items():
            self.edge_controller.register_component(component_name, info)
    
    def _setup_integration(self) -> None:
        """Setup integration between components."""
        # Setup real-time processor callbacks
        self.realtime_processor.add_sensor_callback(self._on_sensor_data_processed)
        self.realtime_processor.add_prediction_callback(self._on_prediction_generated)
        
        self.logger.debug("Component integration configured")
    
    def _on_sensor_data_processed(self, reading: SensorReading) -> None:
        """
        Callback for when sensor data is processed.
        
        Args:
            reading: Processed sensor reading
        """
        try:
            # Store in database
            self.data_persistence.store_sensor_reading(reading)
            
            # Update sensor connectivity status
            for sensor_type, status in reading.sensor_status.items():
                sensor_id = f"{sensor_type}_sensor"
                connectivity_status = "connected" if status else "error"
                self.edge_controller.update_sensor_connectivity(
                    sensor_id, connectivity_status, reading.timestamp
                )
            
            # Send heartbeat to edge controller
            self.edge_controller.component_heartbeat('sensor_fusion', {
                'last_reading': reading.timestamp.isoformat(),
                'valid_reading': reading.is_valid()
            })
            
        except Exception as e:
            self.logger.error(f"Error processing sensor data callback: {e}")
    
    def _on_prediction_generated(self, prediction: Prediction) -> None:
        """
        Callback for when a prediction is generated.
        
        Args:
            prediction: Generated prediction
        """
        try:
            # Store prediction in database
            self.data_persistence.store_prediction(prediction)
            
            # Generate explanation
            if hasattr(self, '_last_sensor_reading') and self._last_sensor_reading:
                explanation = self.xai_engine.explain_prediction(
                    prediction, self._last_sensor_reading
                )
                
                if explanation:
                    self.logger.debug(f"Generated explanation for prediction: {explanation.prediction_id}")
            
            # Process control actions
            actions = self.control_system.process_prediction(prediction)
            prioritized_actions = self.control_system.prioritize_actions(actions)
            
            # Execute high-priority actions immediately
            for action in prioritized_actions[:3]:  # Execute top 3 actions
                success = self.control_system.execute_action(action, prediction)
                
                # Store control action in database
                self.data_persistence.store_control_action(action, success)
            
            # Update prediction accuracy tracking
            self.edge_controller.track_prediction_accuracy(prediction.confidence)
            
            # Send heartbeat to edge controller
            self.edge_controller.component_heartbeat('aqi_predictor', {
                'last_prediction': prediction.timestamp.isoformat(),
                'aqi_value': prediction.aqi_value,
                'confidence': prediction.confidence
            })
            
        except Exception as e:
            self.logger.error(f"Error processing prediction callback: {e}")
    
    def start(self) -> None:
        """Start the air quality monitoring and control system."""
        self.logger.info("Starting Air Quality System...")
        self.running = True
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        try:
            # Start all components
            self._start_components()
            
            # Run main control loop
            self._main_loop()
            
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt")
        except Exception as e:
            self.logger.error(f"System error: {e}")
            raise
        finally:
            self.stop()
    
    def _start_components(self) -> None:
        """Start all system components."""
        # Start edge controller monitoring
        self.edge_controller.start_monitoring(interval_seconds=30)
        
        # Start real-time processor
        self.realtime_processor.start_processing()
        
        # Start sensor fusion continuous collection
        self.sensor_fusion.start_continuous_collection()
        
        # Start control system
        self.control_system.start_system()
        
        self.logger.info("All system components started")
    
    def stop(self) -> None:
        """Stop the air quality system gracefully."""
        self.logger.info("Stopping Air Quality System...")
        self.running = False
        
        try:
            # Stop components in reverse order
            self.control_system.stop_system()
            self.sensor_fusion.stop_continuous_collection()
            self.realtime_processor.stop_processing()
            self.edge_controller.stop_monitoring()
            
            self.logger.info("Air Quality System stopped gracefully")
            
        except Exception as e:
            self.logger.error(f"Error during system shutdown: {e}")
    
    def _signal_handler(self, signum, frame):
        """Handle system signals for graceful shutdown."""
        self.logger.info(f"Received signal {signum}, initiating shutdown...")
        self.running = False
    
    def _main_loop(self) -> None:
        """
        Main system control loop for autonomous operation.
        
        Implements the complete proactive control loop:
        1. Collect sensor data
        2. Process data in real-time
        3. Generate predictions
        4. Execute control actions
        5. Monitor system health
        6. Store historical data
        """
        self.logger.info("Entering main autonomous control loop")
        
        loop_count = 0
        last_health_check = datetime.now()
        last_storage_check = datetime.now()
        
        while self.running:
            try:
                loop_start_time = datetime.now()
                
                # 1. Collect sensor data
                sensor_reading = self.sensor_fusion.collect_sensor_data()
                if sensor_reading:
                    self._last_sensor_reading = sensor_reading
                    
                    # 2. Process data in real-time
                    self.realtime_processor.process_sensor_data(
                        sensor_reading, ProcessingPriority.NORMAL
                    )
                    
                    # 3. Request prediction update for significant changes
                    if self._should_update_prediction(sensor_reading):
                        self.realtime_processor.request_prediction_update(
                            sensor_reading, ProcessingPriority.HIGH
                        )
                
                # 4. System health monitoring (every 5 minutes)
                if (datetime.now() - last_health_check).total_seconds() > 300:
                    health_status = self.edge_controller.monitor_system_health()
                    
                    if health_status['status'] in ['warning', 'critical']:
                        self.logger.warning(f"System health: {health_status['message']}")
                        
                        # Trigger resource optimization if needed
                        if health_status['memory_usage'] > 80:
                            optimization_result = self.edge_controller.optimize_resources()
                            self.logger.info(f"Resource optimization: {len(optimization_result.get('actions_taken', []))} actions")
                    
                    last_health_check = datetime.now()
                
                # 5. Storage management (every hour)
                if (datetime.now() - last_storage_check).total_seconds() > 3600:
                    storage_info = self.data_persistence.check_storage_usage()
                    
                    if storage_info.get('needs_archiving', False):
                        self.logger.info("Storage threshold reached, starting archival process")
                        archive_success = self.data_persistence.archive_old_data()
                        if archive_success:
                            self.logger.info("Data archival completed successfully")
                    
                    last_storage_check = datetime.now()
                
                # 6. Loop timing and statistics
                loop_count += 1
                loop_duration = (datetime.now() - loop_start_time).total_seconds()
                
                if loop_count % 100 == 0:  # Log stats every 100 loops
                    stats = self.get_system_status()
                    self.logger.info(f"System status after {loop_count} loops: "
                                   f"Health={stats['health']['status']}, "
                                   f"Processed={stats['processing']['sensor_readings_processed']} readings")
                
                # Sleep to maintain reasonable loop frequency (every 30 seconds)
                sleep_time = max(0, 30 - loop_duration)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                
            except Exception as e:
                self.logger.error(f"Error in main control loop: {e}")
                if not self.edge_mode:
                    raise
                # In edge mode, continue running even if there are errors
                time.sleep(30)
        
        self.logger.info("Main control loop completed")
    
    def _should_update_prediction(self, reading: SensorReading) -> bool:
        """
        Determine if a prediction update should be triggered.
        
        Args:
            reading: Latest sensor reading
            
        Returns:
            True if prediction update should be triggered
        """
        # Trigger for high pollution levels
        if reading.pm25 > 35 or reading.pm10 > 50 or reading.o3 > 70:
            return True
        
        # Trigger for sensor failures
        failed_sensors = [sensor for sensor, status in reading.sensor_status.items() if not status]
        if len(failed_sensors) > 2:  # More than 2 sensors failed
            return True
        
        return False
    
    def get_system_status(self) -> dict:
        """Get comprehensive system status."""
        try:
            return {
                'timestamp': datetime.now().isoformat(),
                'running': self.running,
                'edge_mode': self.edge_mode,
                'health': self.edge_controller.monitor_system_health(),
                'processing': self.realtime_processor.get_processing_stats(),
                'control': self.control_system.get_system_status(),
                'database': self.data_persistence.get_database_stats(),
                'components': self.edge_controller.get_component_status()
            }
        except Exception as e:
            self.logger.error(f"Failed to get system status: {e}")
            return {'error': str(e)}
    
    def generate_system_report(self, report_type: str = "daily") -> dict:
        """
        Generate comprehensive system report.
        
        Args:
            report_type: Type of report ("daily", "weekly", "monthly")
            
        Returns:
            Dictionary containing system report
        """
        try:
            # Get trend report from data persistence
            trend_report = self.data_persistence.generate_trend_report(report_type)
            
            # Add system performance metrics
            processing_stats = self.realtime_processor.get_processing_stats()
            latency_analysis = self.realtime_processor.get_latency_analysis()
            health_alerts = self.edge_controller.get_health_alerts(hours_back=24)
            
            # Combine into comprehensive report
            system_report = {
                **trend_report,
                'system_performance': {
                    'processing_stats': processing_stats,
                    'latency_analysis': latency_analysis,
                    'health_alerts': len(health_alerts),
                    'critical_alerts': len([a for a in health_alerts if a.get('severity') == 'critical'])
                },
                'autonomous_operation': {
                    'uptime_hours': (datetime.now() - self.edge_controller.start_time).total_seconds() / 3600,
                    'edge_mode': self.edge_mode,
                    'tensorflow_available': TF_AVAILABLE
                }
            }
            
            return system_report
            
        except Exception as e:
            self.logger.error(f"Failed to generate system report: {e}")
            return {'error': str(e)}


def main():
    """Main entry point for the application."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Air Quality Prediction and Control System")
    parser.add_argument(
        "--edge-mode", 
        action="store_true", 
        help="Run in edge device mode (optimized for resource-constrained devices)"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default="INFO",
        help="Set logging level"
    )
    
    args = parser.parse_args()
    
    try:
        # Initialize and start the system
        system = AirQualitySystem(edge_mode=args.edge_mode)
        system.start()
        
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
        sys.exit(0)
    except Exception as e:
        print(f"System startup failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()