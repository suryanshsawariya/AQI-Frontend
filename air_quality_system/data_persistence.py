"""
Data Persistence and Historical Analysis Module.

This module implements local database storage for sensor readings, predictions,
and control actions with automatic archiving and historical analysis capabilities.
"""

import os
import sqlite3
import json
import csv
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
import threading

from .models import SensorReading, Prediction, ControlAction
from .utils import get_logger, DataProcessingError

logger = get_logger(__name__)


class DataPersistenceManager:
    """
    Manages local database storage and historical analysis.
    
    Implements Requirements:
    - 8.1: Store sensor readings, predictions, and control actions in local database
    - 8.2: Maintain at least 30 days of historical data locally
    - 8.3: Archive oldest data when storage reaches 80% capacity
    - 8.4: Generate daily, weekly, and monthly air quality trend reports
    - 8.5: Export historical data in standard formats (CSV, JSON)
    """
    
    def __init__(self, db_path: str = "data/air_quality.db", max_storage_mb: int = 1000):
        """
        Initialize the data persistence manager.
        
        Args:
            db_path: Path to SQLite database file
            max_storage_mb: Maximum storage size in MB before archiving
        """
        self.db_path = db_path
        self.max_storage_bytes = max_storage_mb * 1024 * 1024
        self.lock = threading.RLock()
        
        # Create database directory
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Initialize database
        self._initialize_database()
        
        logger.info(f"DataPersistenceManager initialized with database: {db_path}")
    
    def _initialize_database(self) -> None:
        """Initialize database tables."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Sensor readings table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensor_readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    pm25 REAL NOT NULL,
                    pm10 REAL NOT NULL,
                    no2 REAL NOT NULL,
                    so2 REAL NOT NULL,
                    co REAL NOT NULL,
                    o3 REAL NOT NULL,
                    temperature REAL NOT NULL,
                    humidity REAL NOT NULL,
                    wind_speed REAL NOT NULL,
                    sensor_status TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Predictions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    forecast_horizon INTEGER NOT NULL,
                    aqi_value REAL NOT NULL,
                    aqi_category TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    contributing_factors TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Control actions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS control_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    parameters TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    trigger_aqi REAL NOT NULL,
                    trigger_category TEXT NOT NULL,
                    execution_time TEXT NOT NULL,
                    success BOOLEAN DEFAULT TRUE,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indexes for better query performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sensor_timestamp ON sensor_readings(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_prediction_timestamp ON predictions(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_action_timestamp ON control_actions(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_action_device ON control_actions(device_id)')
            
            conn.commit()
            logger.debug("Database tables initialized")
    
    @contextmanager
    def _get_connection(self):
        """Get database connection with proper locking."""
        with self.lock:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            conn.row_factory = sqlite3.Row  # Enable column access by name
            try:
                yield conn
            finally:
                conn.close()
    
    def store_sensor_reading(self, reading: SensorReading) -> bool:
        """
        Store a sensor reading in the database.
        
        Args:
            reading: SensorReading to store
            
        Returns:
            True if stored successfully
            
        Implements Requirement 8.1
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO sensor_readings 
                    (timestamp, pm25, pm10, no2, so2, co, o3, temperature, humidity, wind_speed, sensor_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    reading.timestamp.isoformat(),
                    reading.pm25,
                    reading.pm10,
                    reading.no2,
                    reading.so2,
                    reading.co,
                    reading.o3,
                    reading.temperature,
                    reading.humidity,
                    reading.wind_speed,
                    json.dumps(reading.sensor_status)
                ))
                
                conn.commit()
                logger.debug(f"Stored sensor reading from {reading.timestamp}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to store sensor reading: {e}")
            return False
    
    def store_prediction(self, prediction: Prediction) -> bool:
        """
        Store a prediction in the database.
        
        Args:
            prediction: Prediction to store
            
        Returns:
            True if stored successfully
            
        Implements Requirement 8.1
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO predictions 
                    (timestamp, forecast_horizon, aqi_value, aqi_category, confidence, contributing_factors)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    prediction.timestamp.isoformat(),
                    prediction.forecast_horizon,
                    prediction.aqi_value,
                    prediction.aqi_category.value,
                    prediction.confidence,
                    json.dumps(prediction.contributing_factors)
                ))
                
                conn.commit()
                logger.debug(f"Stored prediction from {prediction.timestamp}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to store prediction: {e}")
            return False
    
    def store_control_action(self, action: ControlAction, success: bool = True) -> bool:
        """
        Store a control action in the database.
        
        Args:
            action: ControlAction to store
            success: Whether the action was executed successfully
            
        Returns:
            True if stored successfully
            
        Implements Requirement 8.1
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO control_actions 
                    (timestamp, action_type, device_id, parameters, priority, trigger_aqi, 
                     trigger_category, execution_time, success)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    action.trigger_prediction.timestamp.isoformat(),
                    action.action_type.value,
                    action.device_id,
                    json.dumps(action.parameters),
                    action.priority,
                    action.trigger_prediction.aqi_value,
                    action.trigger_prediction.aqi_category.value,
                    action.execution_time.isoformat(),
                    success
                ))
                
                conn.commit()
                logger.debug(f"Stored control action: {action.action_type.value} on {action.device_id}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to store control action: {e}")
            return False
    
    def get_sensor_readings(self, start_time: datetime, end_time: datetime, 
                           limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Retrieve sensor readings from database.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            limit: Maximum number of records to return
            
        Returns:
            List of sensor reading dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = '''
                    SELECT * FROM sensor_readings 
                    WHERE timestamp BETWEEN ? AND ? 
                    ORDER BY timestamp DESC
                '''
                
                if limit:
                    query += f' LIMIT {limit}'
                
                cursor.execute(query, (start_time.isoformat(), end_time.isoformat()))
                
                readings = []
                for row in cursor.fetchall():
                    reading_dict = dict(row)
                    reading_dict['sensor_status'] = json.loads(reading_dict['sensor_status'])
                    readings.append(reading_dict)
                
                return readings
                
        except Exception as e:
            logger.error(f"Failed to retrieve sensor readings: {e}")
            return []
    
    def get_predictions(self, start_time: datetime, end_time: datetime,
                       limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Retrieve predictions from database.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            limit: Maximum number of records to return
            
        Returns:
            List of prediction dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = '''
                    SELECT * FROM predictions 
                    WHERE timestamp BETWEEN ? AND ? 
                    ORDER BY timestamp DESC
                '''
                
                if limit:
                    query += f' LIMIT {limit}'
                
                cursor.execute(query, (start_time.isoformat(), end_time.isoformat()))
                
                predictions = []
                for row in cursor.fetchall():
                    prediction_dict = dict(row)
                    prediction_dict['contributing_factors'] = json.loads(prediction_dict['contributing_factors'])
                    predictions.append(prediction_dict)
                
                return predictions
                
        except Exception as e:
            logger.error(f"Failed to retrieve predictions: {e}")
            return []
    
    def get_control_actions(self, start_time: datetime, end_time: datetime,
                           device_id: Optional[str] = None,
                           limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Retrieve control actions from database.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            device_id: Optional device ID filter
            limit: Maximum number of records to return
            
        Returns:
            List of control action dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = '''
                    SELECT * FROM control_actions 
                    WHERE timestamp BETWEEN ? AND ?
                '''
                params = [start_time.isoformat(), end_time.isoformat()]
                
                if device_id:
                    query += ' AND device_id = ?'
                    params.append(device_id)
                
                query += ' ORDER BY timestamp DESC'
                
                if limit:
                    query += f' LIMIT {limit}'
                
                cursor.execute(query, params)
                
                actions = []
                for row in cursor.fetchall():
                    action_dict = dict(row)
                    action_dict['parameters'] = json.loads(action_dict['parameters'])
                    actions.append(action_dict)
                
                return actions
                
        except Exception as e:
            logger.error(f"Failed to retrieve control actions: {e}")
            return []
    
    def cleanup_old_data(self, days_to_keep: int = 30) -> Dict[str, int]:
        """
        Clean up data older than specified days.
        
        Args:
            days_to_keep: Number of days of data to keep
            
        Returns:
            Dictionary with cleanup statistics
            
        Implements Requirement 8.2: Maintain at least 30 days of historical data
        """
        cutoff_time = datetime.now() - timedelta(days=days_to_keep)
        cleanup_stats = {'sensor_readings': 0, 'predictions': 0, 'control_actions': 0}
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Clean up sensor readings
                cursor.execute('DELETE FROM sensor_readings WHERE timestamp < ?', (cutoff_time.isoformat(),))
                cleanup_stats['sensor_readings'] = cursor.rowcount
                
                # Clean up predictions
                cursor.execute('DELETE FROM predictions WHERE timestamp < ?', (cutoff_time.isoformat(),))
                cleanup_stats['predictions'] = cursor.rowcount
                
                # Clean up control actions
                cursor.execute('DELETE FROM control_actions WHERE timestamp < ?', (cutoff_time.isoformat(),))
                cleanup_stats['control_actions'] = cursor.rowcount
                
                conn.commit()
                
                # Vacuum database to reclaim space
                cursor.execute('VACUUM')
                
                total_deleted = sum(cleanup_stats.values())
                logger.info(f"Cleaned up {total_deleted} old records (older than {days_to_keep} days)")
                
                return cleanup_stats
                
        except Exception as e:
            logger.error(f"Failed to cleanup old data: {e}")
            return cleanup_stats
    
    def check_storage_usage(self) -> Dict[str, Any]:
        """
        Check current storage usage and determine if archiving is needed.
        
        Returns:
            Dictionary with storage information
            
        Implements Requirement 8.3: Archive when storage reaches 80% capacity
        """
        try:
            # Get database file size
            db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            usage_percent = (db_size / self.max_storage_bytes) * 100
            
            # Get record counts
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute('SELECT COUNT(*) FROM sensor_readings')
                sensor_count = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM predictions')
                prediction_count = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM control_actions')
                action_count = cursor.fetchone()[0]
            
            storage_info = {
                'database_size_mb': db_size / (1024 * 1024),
                'max_size_mb': self.max_storage_bytes / (1024 * 1024),
                'usage_percent': usage_percent,
                'needs_archiving': usage_percent >= 80.0,
                'record_counts': {
                    'sensor_readings': sensor_count,
                    'predictions': prediction_count,
                    'control_actions': action_count
                }
            }
            
            if storage_info['needs_archiving']:
                logger.warning(f"Storage usage at {usage_percent:.1f}%, archiving recommended")
            
            return storage_info
            
        except Exception as e:
            logger.error(f"Failed to check storage usage: {e}")
            return {'error': str(e)}
    
    def archive_old_data(self, archive_days: int = 60) -> bool:
        """
        Archive data older than specified days to external files.
        
        Args:
            archive_days: Archive data older than this many days
            
        Returns:
            True if archiving was successful
            
        Implements Requirement 8.3: Automatic archiving
        """
        try:
            cutoff_time = datetime.now() - timedelta(days=archive_days)
            archive_dir = "data/archive"
            os.makedirs(archive_dir, exist_ok=True)
            
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Archive sensor readings
            sensor_file = os.path.join(archive_dir, f"sensor_readings_{timestamp_str}.json")
            old_readings = self.get_sensor_readings(
                datetime.min, cutoff_time, limit=10000
            )
            
            if old_readings:
                with open(sensor_file, 'w') as f:
                    json.dump(old_readings, f, indent=2, default=str)
                logger.info(f"Archived {len(old_readings)} sensor readings to {sensor_file}")
            
            # Archive predictions
            prediction_file = os.path.join(archive_dir, f"predictions_{timestamp_str}.json")
            old_predictions = self.get_predictions(
                datetime.min, cutoff_time, limit=10000
            )
            
            if old_predictions:
                with open(prediction_file, 'w') as f:
                    json.dump(old_predictions, f, indent=2, default=str)
                logger.info(f"Archived {len(old_predictions)} predictions to {prediction_file}")
            
            # Archive control actions
            action_file = os.path.join(archive_dir, f"control_actions_{timestamp_str}.json")
            old_actions = self.get_control_actions(
                datetime.min, cutoff_time, limit=10000
            )
            
            if old_actions:
                with open(action_file, 'w') as f:
                    json.dump(old_actions, f, indent=2, default=str)
                logger.info(f"Archived {len(old_actions)} control actions to {action_file}")
            
            # Clean up archived data from database
            cleanup_stats = self.cleanup_old_data(archive_days)
            logger.info(f"Archiving completed, cleaned up {sum(cleanup_stats.values())} records")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to archive old data: {e}")
            return False
    
    def generate_trend_report(self, report_type: str = "daily", 
                            end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Generate air quality trend reports.
        
        Args:
            report_type: Type of report ("daily", "weekly", "monthly")
            end_date: End date for report (defaults to now)
            
        Returns:
            Dictionary containing trend analysis
            
        Implements Requirement 8.4: Generate trend reports
        """
        if end_date is None:
            end_date = datetime.now()
        
        # Determine time range based on report type
        if report_type == "daily":
            start_date = end_date - timedelta(days=1)
            title = f"Daily Air Quality Report - {end_date.strftime('%Y-%m-%d')}"
        elif report_type == "weekly":
            start_date = end_date - timedelta(weeks=1)
            title = f"Weekly Air Quality Report - {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        elif report_type == "monthly":
            start_date = end_date - timedelta(days=30)
            title = f"Monthly Air Quality Report - {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        else:
            raise ValueError("Report type must be 'daily', 'weekly', or 'monthly'")
        
        try:
            # Get data for the period
            readings = self.get_sensor_readings(start_date, end_date)
            predictions = self.get_predictions(start_date, end_date)
            actions = self.get_control_actions(start_date, end_date)
            
            if not readings:
                return {'error': 'No data available for the specified period'}
            
            # Calculate statistics
            pm25_values = [r['pm25'] for r in readings]
            pm10_values = [r['pm10'] for r in readings]
            o3_values = [r['o3'] for r in readings]
            
            # AQI calculations (simplified)
            aqi_values = []
            for reading in readings:
                aqi = max(
                    reading['pm25'] * 2.0,
                    reading['pm10'] * 1.5,
                    reading['o3'] * 1.2
                )
                aqi_values.append(aqi)
            
            report = {
                'title': title,
                'period': {
                    'start': start_date.isoformat(),
                    'end': end_date.isoformat(),
                    'type': report_type
                },
                'data_summary': {
                    'sensor_readings': len(readings),
                    'predictions': len(predictions),
                    'control_actions': len(actions)
                },
                'air_quality_statistics': {
                    'pm25': {
                        'average': sum(pm25_values) / len(pm25_values),
                        'min': min(pm25_values),
                        'max': max(pm25_values),
                        'median': sorted(pm25_values)[len(pm25_values)//2]
                    },
                    'pm10': {
                        'average': sum(pm10_values) / len(pm10_values),
                        'min': min(pm10_values),
                        'max': max(pm10_values),
                        'median': sorted(pm10_values)[len(pm10_values)//2]
                    },
                    'ozone': {
                        'average': sum(o3_values) / len(o3_values),
                        'min': min(o3_values),
                        'max': max(o3_values),
                        'median': sorted(o3_values)[len(o3_values)//2]
                    },
                    'aqi': {
                        'average': sum(aqi_values) / len(aqi_values),
                        'min': min(aqi_values),
                        'max': max(aqi_values),
                        'median': sorted(aqi_values)[len(aqi_values)//2]
                    }
                },
                'control_actions_summary': self._analyze_control_actions(actions),
                'prediction_accuracy': self._analyze_prediction_accuracy(predictions),
                'generated_at': datetime.now().isoformat()
            }
            
            return report
            
        except Exception as e:
            logger.error(f"Failed to generate trend report: {e}")
            return {'error': str(e)}
    
    def _analyze_control_actions(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze control actions for reporting."""
        if not actions:
            return {'total_actions': 0}
        
        action_types = {}
        device_usage = {}
        success_rate = 0
        
        for action in actions:
            # Count action types
            action_type = action['action_type']
            action_types[action_type] = action_types.get(action_type, 0) + 1
            
            # Count device usage
            device_id = action['device_id']
            device_usage[device_id] = device_usage.get(device_id, 0) + 1
            
            # Calculate success rate
            if action['success']:
                success_rate += 1
        
        success_rate = (success_rate / len(actions)) * 100
        
        return {
            'total_actions': len(actions),
            'action_types': action_types,
            'device_usage': device_usage,
            'success_rate_percent': success_rate
        }
    
    def _analyze_prediction_accuracy(self, predictions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze prediction accuracy for reporting."""
        if not predictions:
            return {'total_predictions': 0}
        
        confidence_values = [p['confidence'] for p in predictions]
        aqi_categories = {}
        
        for prediction in predictions:
            category = prediction['aqi_category']
            aqi_categories[category] = aqi_categories.get(category, 0) + 1
        
        return {
            'total_predictions': len(predictions),
            'average_confidence': sum(confidence_values) / len(confidence_values),
            'min_confidence': min(confidence_values),
            'max_confidence': max(confidence_values),
            'aqi_category_distribution': aqi_categories
        }
    
    def export_data(self, start_time: datetime, end_time: datetime,
                   format_type: str = "csv", output_dir: str = "exports") -> Dict[str, str]:
        """
        Export historical data in standard formats.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            format_type: Export format ("csv" or "json")
            output_dir: Output directory for exported files
            
        Returns:
            Dictionary with paths to exported files
            
        Implements Requirement 8.5: Export data in standard formats
        """
        try:
            os.makedirs(output_dir, exist_ok=True)
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            exported_files = {}
            
            # Export sensor readings
            readings = self.get_sensor_readings(start_time, end_time)
            if readings:
                if format_type == "csv":
                    filename = f"sensor_readings_{timestamp_str}.csv"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_csv(readings, filepath)
                else:  # JSON
                    filename = f"sensor_readings_{timestamp_str}.json"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_json(readings, filepath)
                
                exported_files['sensor_readings'] = filepath
                logger.info(f"Exported {len(readings)} sensor readings to {filepath}")
            
            # Export predictions
            predictions = self.get_predictions(start_time, end_time)
            if predictions:
                if format_type == "csv":
                    filename = f"predictions_{timestamp_str}.csv"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_csv(predictions, filepath)
                else:  # JSON
                    filename = f"predictions_{timestamp_str}.json"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_json(predictions, filepath)
                
                exported_files['predictions'] = filepath
                logger.info(f"Exported {len(predictions)} predictions to {filepath}")
            
            # Export control actions
            actions = self.get_control_actions(start_time, end_time)
            if actions:
                if format_type == "csv":
                    filename = f"control_actions_{timestamp_str}.csv"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_csv(actions, filepath)
                else:  # JSON
                    filename = f"control_actions_{timestamp_str}.json"
                    filepath = os.path.join(output_dir, filename)
                    self._export_to_json(actions, filepath)
                
                exported_files['control_actions'] = filepath
                logger.info(f"Exported {len(actions)} control actions to {filepath}")
            
            return exported_files
            
        except Exception as e:
            logger.error(f"Failed to export data: {e}")
            return {'error': str(e)}
    
    def _export_to_csv(self, data: List[Dict[str, Any]], filepath: str) -> None:
        """Export data to CSV format."""
        if not data:
            return
        
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = data[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for row in data:
                # Convert complex fields to strings
                processed_row = {}
                for key, value in row.items():
                    if isinstance(value, (dict, list)):
                        processed_row[key] = json.dumps(value)
                    else:
                        processed_row[key] = value
                writer.writerow(processed_row)
    
    def _export_to_json(self, data: List[Dict[str, Any]], filepath: str) -> None:
        """Export data to JSON format."""
        with open(filepath, 'w', encoding='utf-8') as jsonfile:
            json.dump(data, jsonfile, indent=2, default=str)
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get comprehensive database statistics."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Get table sizes
                cursor.execute("SELECT COUNT(*) FROM sensor_readings")
                sensor_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM predictions")
                prediction_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM control_actions")
                action_count = cursor.fetchone()[0]
                
                # Get date ranges
                cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM sensor_readings")
                sensor_range = cursor.fetchone()
                
                cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM predictions")
                prediction_range = cursor.fetchone()
                
                # Get database file size
                db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
                
                return {
                    'database_path': self.db_path,
                    'database_size_mb': db_size / (1024 * 1024),
                    'record_counts': {
                        'sensor_readings': sensor_count,
                        'predictions': prediction_count,
                        'control_actions': action_count,
                        'total': sensor_count + prediction_count + action_count
                    },
                    'date_ranges': {
                        'sensor_readings': {
                            'earliest': sensor_range[0],
                            'latest': sensor_range[1]
                        },
                        'predictions': {
                            'earliest': prediction_range[0],
                            'latest': prediction_range[1]
                        }
                    }
                }
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {'error': str(e)}
    
    def get_latest_sensor_reading(self) -> Optional[SensorReading]:
        """Get the most recent sensor reading."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM sensor_readings 
                    ORDER BY timestamp DESC 
                    LIMIT 1
                """)
                
                row = cursor.fetchone()
                if row:
                    return SensorReading(
                        timestamp=datetime.fromisoformat(row[1]),
                        pm25=row[2], pm10=row[3], no2=row[4],
                        so2=row[5], co=row[6], o3=row[7],
                        temperature=row[8], humidity=row[9], wind_speed=row[10],
                        sensor_status={
                            'pm25': bool(row[11]), 'pm10': bool(row[12]),
                            'no2': bool(row[13]), 'so2': bool(row[14]),
                            'co': bool(row[15]), 'o3': bool(row[16])
                        }
                    )
                return None
                
        except Exception as e:
            logger.error(f"Error getting latest sensor reading: {e}")
            return None
    
    def get_latest_prediction(self) -> Optional[Prediction]:
        """Get the most recent prediction."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM predictions 
                    ORDER BY timestamp DESC 
                    LIMIT 1
                """)
                
                row = cursor.fetchone()
                if row:
                    from .models import AQICategory
                    return Prediction(
                        timestamp=datetime.fromisoformat(row[1]),
                        aqi_value=row[2],
                        aqi_category=AQICategory(row[3]),
                        confidence=row[4],
                        forecast_hours=row[5],
                        contributing_factors=json.loads(row[6]) if row[6] else {}
                    )
                return None
                
        except Exception as e:
            logger.error(f"Error getting latest prediction: {e}")
            return None
    
    def get_recent_predictions(self, hours: int = 24) -> List[Prediction]:
        """Get recent predictions within specified hours."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                since_time = datetime.now() - timedelta(hours=hours)
                
                cursor.execute("""
                    SELECT * FROM predictions 
                    WHERE timestamp >= ? 
                    ORDER BY timestamp DESC
                """, (since_time.isoformat(),))
                
                predictions = []
                from .models import AQICategory
                for row in cursor.fetchall():
                    predictions.append(Prediction(
                        timestamp=datetime.fromisoformat(row[1]),
                        aqi_value=row[2],
                        aqi_category=AQICategory(row[3]),
                        confidence=row[4],
                        forecast_hours=row[5],
                        contributing_factors=json.loads(row[6]) if row[6] else {}
                    ))
                
                return predictions
                
        except Exception as e:
            logger.error(f"Error getting recent predictions: {e}")
            return []
    
    def get_recent_control_actions(self, hours: int = 24) -> List[ControlAction]:
        """Get recent control actions within specified hours."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                since_time = datetime.now() - timedelta(hours=hours)
                
                cursor.execute("""
                    SELECT * FROM control_actions 
                    WHERE timestamp >= ? 
                    ORDER BY timestamp DESC
                """, (since_time.isoformat(),))
                
                actions = []
                from .models import ActionType
                for row in cursor.fetchall():
                    actions.append(ControlAction(
                        timestamp=datetime.fromisoformat(row[1]),
                        action_type=ActionType(row[2]),
                        device_id=row[3],
                        parameters=json.loads(row[4]) if row[4] else {},
                        priority=row[5]
                    ))
                
                return actions
                
        except Exception as e:
            logger.error(f"Error getting recent control actions: {e}")
            return []
    
    def get_historical_data(self, start_time: datetime, end_time: datetime) -> dict:
        """Get historical sensor readings and predictions for specified time range."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Get sensor readings
                cursor.execute("""
                    SELECT * FROM sensor_readings 
                    WHERE timestamp BETWEEN ? AND ? 
                    ORDER BY timestamp
                """, (start_time.isoformat(), end_time.isoformat()))
                
                sensor_readings = []
                for row in cursor.fetchall():
                    sensor_readings.append({
                        'timestamp': row[1],
                        'pm25': row[2], 'pm10': row[3], 'no2': row[4],
                        'so2': row[5], 'co': row[6], 'o3': row[7],
                        'temperature': row[8], 'humidity': row[9], 'wind_speed': row[10]
                    })
                
                # Get predictions
                cursor.execute("""
                    SELECT * FROM predictions 
                    WHERE timestamp BETWEEN ? AND ? 
                    ORDER BY timestamp
                """, (start_time.isoformat(), end_time.isoformat()))
                
                predictions = []
                for row in cursor.fetchall():
                    predictions.append({
                        'timestamp': row[1],
                        'aqi_value': row[2],
                        'aqi_category': row[3],
                        'confidence': row[4],
                        'forecast_hours': row[5]
                    })
                
                return {
                    'sensor_readings': sensor_readings,
                    'predictions': predictions,
                    'start_time': start_time.isoformat(),
                    'end_time': end_time.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error getting historical data: {e}")
            return {'sensor_readings': [], 'predictions': []}