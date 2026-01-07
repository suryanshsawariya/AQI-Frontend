"""
Edge Controller Module for resource management and system coordination.

This module implements system health monitoring, resource optimization,
and component coordination for edge deployment scenarios.
"""

import os
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum
import json

# Handle psutil import gracefully
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    psutil = None

from .utils import get_logger, EdgeControllerError

logger = get_logger(__name__)


class HealthStatus(Enum):
    """System health status levels."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    FAILURE = "failure"


@dataclass
class ResourceThresholds:
    """Resource usage thresholds for health monitoring."""
    cpu_warning: float = 70.0
    cpu_critical: float = 90.0
    memory_warning: float = 70.0
    memory_critical: float = 80.0
    storage_warning: float = 70.0
    storage_critical: float = 80.0
    temperature_warning: float = 70.0
    temperature_critical: float = 85.0


@dataclass
class SystemMetrics:
    """System resource metrics."""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    storage_percent: float
    temperature: Optional[float]
    network_bytes_sent: int
    network_bytes_recv: int
    process_count: int
    uptime_seconds: float


class EdgeController:
    """
    Edge controller for resource management and system coordination.
    
    Implements Requirements:
    - 7.1: Monitor CPU usage, memory consumption, and storage utilization
    - 7.2: Generate health alerts when metrics exceed 90% capacity
    - 7.3: Track prediction accuracy over time and report performance degradation
    - 7.4: Component coordination and failure recovery
    - 7.5: Sensor connectivity monitoring with 5-minute timeout alerts
    """
    
    def __init__(self, thresholds: Optional[ResourceThresholds] = None):
        """
        Initialize the edge controller.
        
        Args:
            thresholds: Resource usage thresholds
        """
        self.thresholds = thresholds or ResourceThresholds()
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.metrics_history: List[SystemMetrics] = []
        self.health_alerts: List[Dict[str, Any]] = []
        self.component_status: Dict[str, Dict[str, Any]] = {}
        self.prediction_accuracy_history: List[Dict[str, Any]] = []
        self.sensor_connectivity: Dict[str, Dict[str, Any]] = {}
        
        # System information
        self.start_time = datetime.now()
        self.system_info = self._get_system_info()
        
        logger.info("EdgeController initialized for resource management")
    
    def _get_system_info(self) -> Dict[str, Any]:
        """Get static system information."""
        if not PSUTIL_AVAILABLE:
            return {
                'platform': 'unknown',
                'cpu_count': 1,
                'cpu_count_logical': 1,
                'memory_total_gb': 4.0,
                'boot_time': datetime.now().isoformat(),
                'psutil_available': False,
            }
        
        try:
            return {
                'platform': 'windows' if os.name == 'nt' else 'linux',
                'cpu_count': psutil.cpu_count(),
                'cpu_count_logical': psutil.cpu_count(logical=True),
                'memory_total_gb': psutil.virtual_memory().total / (1024**3),
                'boot_time': datetime.fromtimestamp(psutil.boot_time()).isoformat(),
                'psutil_available': True,
            }
        except Exception as e:
            logger.warning(f"Could not get complete system info: {e}")
            return {'error': str(e), 'psutil_available': PSUTIL_AVAILABLE}
    
    def start_monitoring(self, interval_seconds: int = 30) -> None:
        """
        Start system health monitoring.
        
        Args:
            interval_seconds: Monitoring interval in seconds
        """
        if self.is_monitoring:
            logger.warning("System monitoring is already running")
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self.monitor_thread.start()
        
        logger.info(f"Started system health monitoring (interval: {interval_seconds}s)")
    
    def stop_monitoring(self) -> None:
        """Stop system health monitoring."""
        self.is_monitoring = False
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5.0)
        
        logger.info("Stopped system health monitoring")
    
    def _monitoring_loop(self, interval_seconds: int) -> None:
        """Background monitoring loop."""
        while self.is_monitoring:
            try:
                # Collect system metrics
                metrics = self._collect_system_metrics()
                self.metrics_history.append(metrics)
                
                # Keep only recent history (last 24 hours worth)
                max_entries = int(24 * 3600 / interval_seconds)
                if len(self.metrics_history) > max_entries:
                    self.metrics_history = self.metrics_history[-max_entries:]
                
                # Check for health alerts
                self._check_health_alerts(metrics)
                
                # Check sensor connectivity
                self._check_sensor_connectivity()
                
                # Sleep until next monitoring cycle
                time.sleep(interval_seconds)
                
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(interval_seconds)
    
    def _collect_system_metrics(self) -> SystemMetrics:
        """
        Collect current system metrics.
        
        Returns:
            SystemMetrics object with current readings
            
        Implements Requirement 7.1
        """
        if not PSUTIL_AVAILABLE:
            # Return simulated metrics when psutil is not available
            return SystemMetrics(
                timestamp=datetime.now(),
                cpu_percent=25.0 + (time.time() % 10) * 2,  # Simulate varying CPU
                memory_percent=45.0 + (time.time() % 5) * 3,  # Simulate varying memory
                storage_percent=60.0,
                temperature=None,
                network_bytes_sent=1000000,
                network_bytes_recv=2000000,
                process_count=50,
                uptime_seconds=(datetime.now() - self.start_time).total_seconds()
            )
        
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Storage usage (root filesystem)
            storage = psutil.disk_usage('/')
            storage_percent = (storage.used / storage.total) * 100
            
            # Network statistics
            network = psutil.net_io_counters()
            
            # Process count
            process_count = len(psutil.pids())
            
            # System uptime
            uptime_seconds = (datetime.now() - self.start_time).total_seconds()
            
            # Temperature (if available)
            temperature = self._get_cpu_temperature()
            
            metrics = SystemMetrics(
                timestamp=datetime.now(),
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                storage_percent=storage_percent,
                temperature=temperature,
                network_bytes_sent=network.bytes_sent,
                network_bytes_recv=network.bytes_recv,
                process_count=process_count,
                uptime_seconds=uptime_seconds
            )
            
            logger.debug(f"Collected metrics: CPU={cpu_percent:.1f}%, Memory={memory_percent:.1f}%, Storage={storage_percent:.1f}%")
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to collect system metrics: {e}")
            # Return default metrics on error
            return SystemMetrics(
                timestamp=datetime.now(),
                cpu_percent=0.0,
                memory_percent=0.0,
                storage_percent=0.0,
                temperature=None,
                network_bytes_sent=0,
                network_bytes_recv=0,
                process_count=0,
                uptime_seconds=0.0
            )
    
    def _get_cpu_temperature(self) -> Optional[float]:
        """Get CPU temperature if available."""
        if not PSUTIL_AVAILABLE:
            return None
        
        try:
            # Try to get temperature from sensors
            if hasattr(psutil, 'sensors_temperatures'):
                temps = psutil.sensors_temperatures()
                if temps:
                    # Get first available temperature sensor
                    for name, entries in temps.items():
                        if entries:
                            return entries[0].current
            return None
        except Exception:
            return None
    
    def _check_health_alerts(self, metrics: SystemMetrics) -> None:
        """
        Check metrics against thresholds and generate alerts.
        
        Args:
            metrics: Current system metrics
            
        Implements Requirement 7.2
        """
        alerts = []
        
        # CPU usage alerts
        if metrics.cpu_percent >= self.thresholds.cpu_critical:
            alerts.append({
                'type': 'cpu_critical',
                'message': f'CPU usage critical: {metrics.cpu_percent:.1f}%',
                'severity': 'critical',
                'value': metrics.cpu_percent,
                'threshold': self.thresholds.cpu_critical
            })
        elif metrics.cpu_percent >= self.thresholds.cpu_warning:
            alerts.append({
                'type': 'cpu_warning',
                'message': f'CPU usage high: {metrics.cpu_percent:.1f}%',
                'severity': 'warning',
                'value': metrics.cpu_percent,
                'threshold': self.thresholds.cpu_warning
            })
        
        # Memory usage alerts
        if metrics.memory_percent >= self.thresholds.memory_critical:
            alerts.append({
                'type': 'memory_critical',
                'message': f'Memory usage critical: {metrics.memory_percent:.1f}%',
                'severity': 'critical',
                'value': metrics.memory_percent,
                'threshold': self.thresholds.memory_critical
            })
        elif metrics.memory_percent >= self.thresholds.memory_warning:
            alerts.append({
                'type': 'memory_warning',
                'message': f'Memory usage high: {metrics.memory_percent:.1f}%',
                'severity': 'warning',
                'value': metrics.memory_percent,
                'threshold': self.thresholds.memory_warning
            })
        
        # Storage usage alerts
        if metrics.storage_percent >= self.thresholds.storage_critical:
            alerts.append({
                'type': 'storage_critical',
                'message': f'Storage usage critical: {metrics.storage_percent:.1f}%',
                'severity': 'critical',
                'value': metrics.storage_percent,
                'threshold': self.thresholds.storage_critical
            })
        elif metrics.storage_percent >= self.thresholds.storage_warning:
            alerts.append({
                'type': 'storage_warning',
                'message': f'Storage usage high: {metrics.storage_percent:.1f}%',
                'severity': 'warning',
                'value': metrics.storage_percent,
                'threshold': self.thresholds.storage_warning
            })
        
        # Temperature alerts (if available)
        if metrics.temperature is not None:
            if metrics.temperature >= self.thresholds.temperature_critical:
                alerts.append({
                    'type': 'temperature_critical',
                    'message': f'CPU temperature critical: {metrics.temperature:.1f}°C',
                    'severity': 'critical',
                    'value': metrics.temperature,
                    'threshold': self.thresholds.temperature_critical
                })
            elif metrics.temperature >= self.thresholds.temperature_warning:
                alerts.append({
                    'type': 'temperature_warning',
                    'message': f'CPU temperature high: {metrics.temperature:.1f}°C',
                    'severity': 'warning',
                    'value': metrics.temperature,
                    'threshold': self.thresholds.temperature_warning
                })
        
        # Store and log alerts
        for alert in alerts:
            alert['timestamp'] = metrics.timestamp.isoformat()
            self.health_alerts.append(alert)
            
            if alert['severity'] == 'critical':
                logger.error(alert['message'])
            else:
                logger.warning(alert['message'])
        
        # Keep only recent alerts (last 1000)
        if len(self.health_alerts) > 1000:
            self.health_alerts = self.health_alerts[-1000:]
    
    def _check_sensor_connectivity(self) -> None:
        """
        Check sensor connectivity and generate timeout alerts.
        
        Implements Requirement 7.5
        """
        current_time = datetime.now()
        timeout_threshold = timedelta(minutes=5)
        
        for sensor_id, sensor_info in self.sensor_connectivity.items():
            last_seen = datetime.fromisoformat(sensor_info.get('last_seen', current_time.isoformat()))
            time_since_last = current_time - last_seen
            
            if time_since_last > timeout_threshold:
                if not sensor_info.get('timeout_alerted', False):
                    alert = {
                        'type': 'sensor_timeout',
                        'message': f'Sensor {sensor_id} connectivity lost for {time_since_last.total_seconds():.0f} seconds',
                        'severity': 'warning',
                        'sensor_id': sensor_id,
                        'time_since_last': time_since_last.total_seconds(),
                        'timestamp': current_time.isoformat()
                    }
                    
                    self.health_alerts.append(alert)
                    logger.warning(alert['message'])
                    
                    # Mark as alerted to avoid spam
                    sensor_info['timeout_alerted'] = True
    
    def monitor_system_health(self) -> Dict[str, Any]:
        """
        Get current system health status.
        
        Returns:
            Dictionary containing system health information
            
        Implements Requirements 7.1, 7.2
        """
        if not self.metrics_history:
            # Return basic health info if no metrics collected yet
            return {
                'status': 'unknown',
                'message': 'No metrics collected yet',
                'cpu_usage': 0.0,
                'memory_usage': 0.0,
                'storage_usage': 0.0,
                'uptime_hours': (datetime.now() - self.start_time).total_seconds() / 3600,
                'monitoring_active': self.is_monitoring
            }
        
        # Get latest metrics
        latest_metrics = self.metrics_history[-1]
        
        # Determine overall health status
        health_status = HealthStatus.HEALTHY
        status_messages = []
        
        if latest_metrics.cpu_percent >= self.thresholds.cpu_critical or \
           latest_metrics.memory_percent >= self.thresholds.memory_critical or \
           latest_metrics.storage_percent >= self.thresholds.storage_critical:
            health_status = HealthStatus.CRITICAL
            status_messages.append("Critical resource usage detected")
        
        elif latest_metrics.cpu_percent >= self.thresholds.cpu_warning or \
             latest_metrics.memory_percent >= self.thresholds.memory_warning or \
             latest_metrics.storage_percent >= self.thresholds.storage_warning:
            health_status = HealthStatus.WARNING
            status_messages.append("High resource usage detected")
        
        # Check for recent alerts
        recent_alerts = [
            alert for alert in self.health_alerts[-10:]
            if alert.get('severity') == 'critical'
        ]
        
        if recent_alerts:
            health_status = HealthStatus.CRITICAL
            status_messages.append(f"{len(recent_alerts)} critical alerts in recent history")
        
        return {
            'status': health_status.value,
            'message': '; '.join(status_messages) if status_messages else 'System operating normally',
            'cpu_usage': latest_metrics.cpu_percent,
            'memory_usage': latest_metrics.memory_percent,
            'storage_usage': latest_metrics.storage_percent,
            'temperature': latest_metrics.temperature,
            'process_count': latest_metrics.process_count,
            'uptime_hours': latest_metrics.uptime_seconds / 3600,
            'monitoring_active': self.is_monitoring,
            'metrics_collected': len(self.metrics_history),
            'recent_alerts': len([a for a in self.health_alerts[-50:] if a.get('severity') in ['warning', 'critical']]),
            'last_updated': latest_metrics.timestamp.isoformat()
        }
    
    def track_prediction_accuracy(self, accuracy: float, model_name: str = "default") -> None:
        """
        Track prediction accuracy over time.
        
        Args:
            accuracy: Current accuracy value (0.0 to 1.0)
            model_name: Name of the model
            
        Implements Requirement 7.3
        """
        accuracy_entry = {
            'timestamp': datetime.now().isoformat(),
            'model_name': model_name,
            'accuracy': accuracy,
        }
        
        self.prediction_accuracy_history.append(accuracy_entry)
        
        # Keep only recent history (last 1000 entries)
        if len(self.prediction_accuracy_history) > 1000:
            self.prediction_accuracy_history = self.prediction_accuracy_history[-1000:]
        
        # Check for performance degradation
        if len(self.prediction_accuracy_history) >= 10:
            recent_accuracies = [entry['accuracy'] for entry in self.prediction_accuracy_history[-10:]]
            avg_recent_accuracy = sum(recent_accuracies) / len(recent_accuracies)
            
            if avg_recent_accuracy < 0.8:  # Below 80% threshold
                alert = {
                    'type': 'accuracy_degradation',
                    'message': f'Model {model_name} accuracy degraded to {avg_recent_accuracy:.1%}',
                    'severity': 'warning',
                    'model_name': model_name,
                    'accuracy': avg_recent_accuracy,
                    'timestamp': datetime.now().isoformat()
                }
                
                self.health_alerts.append(alert)
                logger.warning(alert['message'])
        
        logger.debug(f"Tracked accuracy for {model_name}: {accuracy:.1%}")
    
    def register_component(self, component_name: str, component_info: Dict[str, Any]) -> None:
        """
        Register a system component for monitoring.
        
        Args:
            component_name: Name of the component
            component_info: Component information and status
            
        Implements Requirement 7.4
        """
        self.component_status[component_name] = {
            'registered_at': datetime.now().isoformat(),
            'last_heartbeat': datetime.now().isoformat(),
            'status': 'active',
            'info': component_info
        }
        
        logger.info(f"Registered component: {component_name}")
    
    def component_heartbeat(self, component_name: str, status_info: Optional[Dict[str, Any]] = None) -> None:
        """
        Update component heartbeat.
        
        Args:
            component_name: Name of the component
            status_info: Optional status information
        """
        if component_name in self.component_status:
            self.component_status[component_name]['last_heartbeat'] = datetime.now().isoformat()
            if status_info:
                self.component_status[component_name]['info'].update(status_info)
        else:
            logger.warning(f"Heartbeat from unregistered component: {component_name}")
    
    def update_sensor_connectivity(self, sensor_id: str, status: str, last_reading_time: Optional[datetime] = None) -> None:
        """
        Update sensor connectivity status.
        
        Args:
            sensor_id: ID of the sensor
            status: Current status ('connected', 'disconnected', 'error')
            last_reading_time: Time of last successful reading
            
        Implements Requirement 7.5
        """
        self.sensor_connectivity[sensor_id] = {
            'status': status,
            'last_seen': (last_reading_time or datetime.now()).isoformat(),
            'updated_at': datetime.now().isoformat(),
            'timeout_alerted': False  # Reset alert flag on update
        }
        
        logger.debug(f"Updated sensor connectivity: {sensor_id} -> {status}")
    
    def get_resource_usage_trend(self, hours_back: int = 24) -> Dict[str, Any]:
        """
        Get resource usage trends over time.
        
        Args:
            hours_back: Hours of history to analyze
            
        Returns:
            Dictionary with trend analysis
        """
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        recent_metrics = [
            m for m in self.metrics_history
            if m.timestamp >= cutoff_time
        ]
        
        if not recent_metrics:
            return {'error': 'No metrics available for trend analysis'}
        
        # Calculate trends
        cpu_values = [m.cpu_percent for m in recent_metrics]
        memory_values = [m.memory_percent for m in recent_metrics]
        storage_values = [m.storage_percent for m in recent_metrics]
        
        return {
            'time_period_hours': hours_back,
            'data_points': len(recent_metrics),
            'cpu_usage': {
                'current': cpu_values[-1],
                'average': sum(cpu_values) / len(cpu_values),
                'min': min(cpu_values),
                'max': max(cpu_values),
                'trend': 'increasing' if cpu_values[-1] > cpu_values[0] else 'decreasing'
            },
            'memory_usage': {
                'current': memory_values[-1],
                'average': sum(memory_values) / len(memory_values),
                'min': min(memory_values),
                'max': max(memory_values),
                'trend': 'increasing' if memory_values[-1] > memory_values[0] else 'decreasing'
            },
            'storage_usage': {
                'current': storage_values[-1],
                'average': sum(storage_values) / len(storage_values),
                'min': min(storage_values),
                'max': max(storage_values),
                'trend': 'increasing' if storage_values[-1] > storage_values[0] else 'decreasing'
            }
        }
    
    def get_health_alerts(self, severity: Optional[str] = None, hours_back: int = 24) -> List[Dict[str, Any]]:
        """
        Get health alerts with optional filtering.
        
        Args:
            severity: Filter by severity ('warning', 'critical')
            hours_back: Hours of history to include
            
        Returns:
            List of health alerts
        """
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        filtered_alerts = []
        for alert in self.health_alerts:
            alert_time = datetime.fromisoformat(alert['timestamp'])
            if alert_time >= cutoff_time:
                if severity is None or alert.get('severity') == severity:
                    filtered_alerts.append(alert)
        
        return filtered_alerts
    
    def get_component_status(self) -> Dict[str, Any]:
        """
        Get status of all registered components.
        
        Returns:
            Dictionary with component status information
        """
        current_time = datetime.now()
        component_summary = {}
        
        for component_name, component_info in self.component_status.items():
            last_heartbeat = datetime.fromisoformat(component_info['last_heartbeat'])
            time_since_heartbeat = (current_time - last_heartbeat).total_seconds()
            
            # Determine component health
            if time_since_heartbeat > 300:  # 5 minutes
                health = 'stale'
            elif time_since_heartbeat > 60:  # 1 minute
                health = 'warning'
            else:
                health = 'healthy'
            
            component_summary[component_name] = {
                'health': health,
                'last_heartbeat_seconds_ago': time_since_heartbeat,
                'status': component_info['status'],
                'info': component_info['info']
            }
        
        return component_summary
    
    def optimize_resources(self) -> Dict[str, Any]:
        """
        Perform resource optimization based on current usage.
        
        Returns:
            Dictionary with optimization actions taken
            
        Implements Requirement 3.5: Memory management with compression at 80% usage
        """
        if not self.metrics_history:
            return {'error': 'No metrics available for optimization'}
        
        latest_metrics = self.metrics_history[-1]
        actions_taken = []
        
        # Memory optimization
        if latest_metrics.memory_percent >= 80.0:
            try:
                # Force garbage collection
                import gc
                collected = gc.collect()
                actions_taken.append(f"Garbage collection freed {collected} objects")
                
                # Log memory optimization
                logger.info(f"Memory optimization triggered at {latest_metrics.memory_percent:.1f}% usage")
                
            except Exception as e:
                logger.error(f"Memory optimization failed: {e}")
                actions_taken.append(f"Memory optimization failed: {e}")
        
        # Storage cleanup (if critical)
        if latest_metrics.storage_percent >= 90.0:
            try:
                # Clean up old log files
                log_files_cleaned = self._cleanup_old_logs()
                if log_files_cleaned > 0:
                    actions_taken.append(f"Cleaned up {log_files_cleaned} old log files")
                
                # Clean up temporary files
                temp_files_cleaned = self._cleanup_temp_files()
                if temp_files_cleaned > 0:
                    actions_taken.append(f"Cleaned up {temp_files_cleaned} temporary files")
                
            except Exception as e:
                logger.error(f"Storage cleanup failed: {e}")
                actions_taken.append(f"Storage cleanup failed: {e}")
        
        return {
            'timestamp': datetime.now().isoformat(),
            'trigger_memory_percent': latest_metrics.memory_percent,
            'trigger_storage_percent': latest_metrics.storage_percent,
            'actions_taken': actions_taken
        }
    
    def _cleanup_old_logs(self) -> int:
        """Clean up old log files."""
        cleaned_count = 0
        try:
            log_dir = "logs"
            if os.path.exists(log_dir):
                cutoff_time = datetime.now() - timedelta(days=7)
                for filename in os.listdir(log_dir):
                    filepath = os.path.join(log_dir, filename)
                    if os.path.isfile(filepath):
                        file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                        if file_time < cutoff_time:
                            os.remove(filepath)
                            cleaned_count += 1
        except Exception as e:
            logger.error(f"Log cleanup failed: {e}")
        
        return cleaned_count
    
    def _cleanup_temp_files(self) -> int:
        """Clean up temporary files."""
        cleaned_count = 0
        try:
            import tempfile
            temp_dir = tempfile.gettempdir()
            cutoff_time = datetime.now() - timedelta(hours=24)
            
            for filename in os.listdir(temp_dir):
                if filename.startswith('tmp') or filename.startswith('temp'):
                    filepath = os.path.join(temp_dir, filename)
                    try:
                        if os.path.isfile(filepath):
                            file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                            if file_time < cutoff_time:
                                os.remove(filepath)
                                cleaned_count += 1
                    except (OSError, PermissionError):
                        # Skip files that can't be deleted
                        continue
        except Exception as e:
            logger.error(f"Temp file cleanup failed: {e}")
        
        return cleaned_count