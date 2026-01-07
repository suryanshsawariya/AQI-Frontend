"""
Database manager for storing and retrieving air quality data.
"""

import sqlite3
import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
import os

from models import AirQualityMeasurement, AQICalculation, DataSummary
from config import DATABASE_PATH

logger = logging.getLogger(__name__)

class DatabaseManager:
    """
    Manages SQLite database operations for air quality data.
    
    Handles storage and retrieval of measurements, AQI calculations,
    and provides data analysis capabilities.
    """
    
    def __init__(self, db_path: str = DATABASE_PATH):
        """
        Initialize the database manager.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        
        # Create database directory if it doesn't exist
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Initialize database tables
        self._initialize_database()
        
        logger.info(f"Database manager initialized with path: {db_path}")
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
        finally:
            conn.close()
    
    def _initialize_database(self):
        """Create database tables if they don't exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Measurements table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location_id INTEGER NOT NULL,
                    location_name TEXT NOT NULL,
                    city TEXT NOT NULL,
                    country TEXT NOT NULL,
                    parameter TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL,
                    timestamp DATETIME NOT NULL,
                    coordinates TEXT,
                    source_name TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(location_id, parameter, timestamp)
                )
            """)
            
            # AQI calculations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS aqi_calculations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    city TEXT NOT NULL,
                    pm25_value REAL,
                    pm10_value REAL,
                    pm25_aqi INTEGER,
                    pm10_aqi INTEGER,
                    overall_aqi INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    color TEXT NOT NULL,
                    description TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(timestamp, city)
                )
            """)
            
            # Create indexes for better performance
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_measurements_city_param_time 
                ON measurements(city, parameter, timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_measurements_timestamp 
                ON measurements(timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_aqi_city_time 
                ON aqi_calculations(city, timestamp)
            """)
            
            conn.commit()
            logger.info("Database tables initialized successfully")
    
    def store_measurements(self, measurements: List[AirQualityMeasurement]) -> int:
        """
        Store air quality measurements in the database.
        
        Args:
            measurements: List of AirQualityMeasurement objects
            
        Returns:
            Number of measurements successfully stored
        """
        if not measurements:
            return 0
        
        stored_count = 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            for measurement in measurements:
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO measurements 
                        (location_id, location_name, city, country, parameter, 
                         value, unit, timestamp, coordinates, source_name)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        measurement.location_id,
                        measurement.location_name,
                        measurement.city,
                        measurement.country,
                        measurement.parameter,
                        measurement.value,
                        measurement.unit,
                        measurement.timestamp,
                        str(measurement.coordinates) if measurement.coordinates else None,
                        measurement.source_name
                    ))
                    
                    if cursor.rowcount > 0:
                        stored_count += 1
                        
                except Exception as e:
                    logger.error(f"Failed to store measurement: {e}")
                    continue
            
            conn.commit()
        
        logger.info(f"Stored {stored_count} new measurements out of {len(measurements)}")
        return stored_count
    
    def store_aqi_calculation(self, aqi_calc: AQICalculation) -> bool:
        """
        Store AQI calculation in the database.
        
        Args:
            aqi_calc: AQICalculation object
            
        Returns:
            True if stored successfully, False otherwise
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO aqi_calculations 
                    (timestamp, city, pm25_value, pm10_value, pm25_aqi, pm10_aqi,
                     overall_aqi, category, color, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    aqi_calc.timestamp,
                    aqi_calc.city,
                    aqi_calc.pm25_value,
                    aqi_calc.pm10_value,
                    aqi_calc.pm25_aqi,
                    aqi_calc.pm10_aqi,
                    aqi_calc.overall_aqi,
                    aqi_calc.category,
                    aqi_calc.color,
                    aqi_calc.description
                ))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Failed to store AQI calculation: {e}")
            return False
    
    def get_latest_measurements(self, city: str, parameters: List[str] = None,
                              hours_back: int = 24) -> List[AirQualityMeasurement]:
        """
        Get the latest measurements for a city.
        
        Args:
            city: City name
            parameters: List of parameters to retrieve
            hours_back: How many hours back to look
            
        Returns:
            List of AirQualityMeasurement objects
        """
        since_time = datetime.now() - timedelta(hours=hours_back)
        
        query = """
            SELECT * FROM measurements 
            WHERE city = ? AND timestamp >= ?
        """
        params = [city, since_time]
        
        if parameters:
            placeholders = ','.join(['?' for _ in parameters])
            query += f" AND parameter IN ({placeholders})"
            params.extend(parameters)
        
        query += " ORDER BY timestamp DESC"
        
        measurements = []
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                
                for row in cursor.fetchall():
                    measurement = AirQualityMeasurement(
                        location_id=row['location_id'],
                        location_name=row['location_name'],
                        city=row['city'],
                        country=row['country'],
                        parameter=row['parameter'],
                        value=row['value'],
                        unit=row['unit'],
                        timestamp=datetime.fromisoformat(row['timestamp']),
                        coordinates=eval(row['coordinates']) if row['coordinates'] else None,
                        source_name=row['source_name']
                    )
                    measurements.append(measurement)
                    
        except Exception as e:
            logger.error(f"Failed to get latest measurements: {e}")
        
        return measurements
    
    def get_historical_data(self, city: str, parameter: str,
                           start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Get historical data as a pandas DataFrame.
        
        Args:
            city: City name
            parameter: Parameter to retrieve
            start_date: Start date
            end_date: End date
            
        Returns:
            pandas DataFrame with historical data
        """
        query = """
            SELECT timestamp, value, location_name, source_name
            FROM measurements 
            WHERE city = ? AND parameter = ? 
            AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp
        """
        
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query(
                    query, 
                    conn, 
                    params=[city, parameter, start_date, end_date],
                    parse_dates=['timestamp']
                )
                
                logger.info(f"Retrieved {len(df)} historical records for {parameter} in {city}")
                return df
                
        except Exception as e:
            logger.error(f"Failed to get historical data: {e}")
            return pd.DataFrame()
    
    def get_data_summary(self, city: str, parameter: str,
                        start_date: datetime = None, end_date: datetime = None) -> Optional[DataSummary]:
        """
        Get summary statistics for air quality data.
        
        Args:
            city: City name
            parameter: Parameter to analyze
            start_date: Start date (optional)
            end_date: End date (optional)
            
        Returns:
            DataSummary object or None if no data
        """
        query = """
            SELECT 
                COUNT(*) as total_count,
                MIN(timestamp) as min_date,
                MAX(timestamp) as max_date,
                AVG(value) as avg_value,
                MIN(value) as min_value,
                MAX(value) as max_value
            FROM measurements 
            WHERE city = ? AND parameter = ?
        """
        params = [city, parameter]
        
        if start_date and end_date:
            query += " AND timestamp BETWEEN ? AND ?"
            params.extend([start_date, end_date])
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                row = cursor.fetchone()
                
                if row['total_count'] == 0:
                    return None
                
                # Get median and standard deviation
                value_query = """
                    SELECT value FROM measurements 
                    WHERE city = ? AND parameter = ?
                """
                value_params = [city, parameter]
                
                if start_date and end_date:
                    value_query += " AND timestamp BETWEEN ? AND ?"
                    value_params.extend([start_date, end_date])
                
                df = pd.read_sql_query(value_query, conn, params=value_params)
                
                return DataSummary(
                    city=city,
                    parameter=parameter,
                    total_measurements=row['total_count'],
                    date_range_start=datetime.fromisoformat(row['min_date']),
                    date_range_end=datetime.fromisoformat(row['max_date']),
                    average_value=row['avg_value'],
                    min_value=row['min_value'],
                    max_value=row['max_value'],
                    median_value=df['value'].median(),
                    std_deviation=df['value'].std()
                )
                
        except Exception as e:
            logger.error(f"Failed to get data summary: {e}")
            return None
    
    def get_latest_aqi(self, city: str) -> Optional[AQICalculation]:
        """
        Get the latest AQI calculation for a city.
        
        Args:
            city: City name
            
        Returns:
            AQICalculation object or None if not found
        """
        query = """
            SELECT * FROM aqi_calculations 
            WHERE city = ? 
            ORDER BY timestamp DESC 
            LIMIT 1
        """
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, [city])
                row = cursor.fetchone()
                
                if row:
                    return AQICalculation(
                        timestamp=datetime.fromisoformat(row['timestamp']),
                        city=row['city'],
                        pm25_value=row['pm25_value'],
                        pm10_value=row['pm10_value'],
                        pm25_aqi=row['pm25_aqi'],
                        pm10_aqi=row['pm10_aqi'],
                        overall_aqi=row['overall_aqi'],
                        category=row['category'],
                        color=row['color'],
                        description=row['description']
                    )
                    
        except Exception as e:
            logger.error(f"Failed to get latest AQI: {e}")
        
        return None
    
    def export_to_csv(self, output_path: str, city: str = None,
                     start_date: datetime = None, end_date: datetime = None) -> bool:
        """
        Export data to CSV file.
        
        Args:
            output_path: Path for the output CSV file
            city: City to filter by (optional)
            start_date: Start date filter (optional)
            end_date: End date filter (optional)
            
        Returns:
            True if export successful, False otherwise
        """
        try:
            query = "SELECT * FROM measurements WHERE 1=1"
            params = []
            
            if city:
                query += " AND city = ?"
                params.append(city)
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            
            query += " ORDER BY timestamp"
            
            with self.get_connection() as conn:
                df = pd.read_sql_query(query, conn, params=params)
                df.to_csv(output_path, index=False)
                
            logger.info(f"Exported {len(df)} records to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export to CSV: {e}")
            return False
    
    def get_database_stats(self) -> Dict[str, Any]:
        """
        Get database statistics.
        
        Returns:
            Dictionary with database statistics
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Get table counts
                cursor.execute("SELECT COUNT(*) FROM measurements")
                measurement_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM aqi_calculations")
                aqi_count = cursor.fetchone()[0]
                
                # Get date range
                cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM measurements")
                date_range = cursor.fetchone()
                
                # Get unique cities
                cursor.execute("SELECT COUNT(DISTINCT city) FROM measurements")
                city_count = cursor.fetchone()[0]
                
                # Get database file size
                db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
                
                return {
                    'database_path': self.db_path,
                    'database_size_mb': db_size / (1024 * 1024),
                    'measurement_count': measurement_count,
                    'aqi_calculation_count': aqi_count,
                    'unique_cities': city_count,
                    'date_range_start': date_range[0],
                    'date_range_end': date_range[1]
                }
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {}