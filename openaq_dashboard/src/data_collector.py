"""
Data collection service for fetching and processing air quality data.
"""

import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, Any

from openaq_client import OpenAQClient
from database import DatabaseManager
from aqi_calculator import AQICalculator
from config import FETCH_INTERVAL_MINUTES, HISTORICAL_YEARS, PRIMARY_PARAMETERS

logger = logging.getLogger(__name__)

class DataCollector:
    """
    Service for collecting real-time and historical air quality data.
    
    Manages periodic data fetching, AQI calculations, and database storage
    with proper error handling and status reporting.
    """
    
    def __init__(self, city: str, country: str = None):
        """
        Initialize the data collector.
        
        Args:
            city: City name to collect data for
            country: Country code (optional)
        """
        self.city = city
        self.country = country
        
        # Initialize components
        self.api_client = OpenAQClient()
        self.database = DatabaseManager()
        self.aqi_calculator = AQICalculator()
        
        # Collection state
        self.is_collecting = False
        self.collection_thread: Optional[threading.Thread] = None
        self.last_fetch_time: Optional[datetime] = None
        self.fetch_count = 0
        self.error_count = 0
        
        # Status callbacks
        self.status_callbacks: list[Callable] = []
        
        logger.info(f"Data collector initialized for {city}, {country}")
    
    def add_status_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """
        Add a callback function to receive status updates.
        
        Args:
            callback: Function to call with status updates
        """
        self.status_callbacks.append(callback)
    
    def _notify_status(self, status: Dict[str, Any]):
        """Notify all registered callbacks of status changes."""
        for callback in self.status_callbacks:
            try:
                callback(status)
            except Exception as e:
                logger.error(f"Error in status callback: {e}")
    
    def test_connection(self) -> tuple[bool, str]:
        """
        Test connection to the OpenAQ API.
        
        Returns:
            Tuple of (success, message)
        """
        return self.api_client.test_connection()
    
    def fetch_historical_data(self, progress_callback: Callable[[int, str], None] = None) -> bool:
        """
        Fetch historical data for the past 5 years.
        
        Args:
            progress_callback: Optional callback for progress updates
            
        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Starting historical data fetch for {self.city}")
        
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=365 * HISTORICAL_YEARS)
            
            if progress_callback:
                progress_callback(0, "Starting historical data fetch...")
            
            # Fetch data for each parameter
            total_measurements = 0
            
            for i, parameter in enumerate(PRIMARY_PARAMETERS):
                if progress_callback:
                    progress = int((i / len(PRIMARY_PARAMETERS)) * 50)  # 50% for fetching
                    progress_callback(progress, f"Fetching {parameter} data...")
                
                measurements = self.api_client.get_historical_data(
                    city=self.city,
                    country=self.country,
                    start_date=start_date,
                    end_date=end_date,
                    parameters=[parameter]
                )
                
                if measurements:
                    stored_count = self.database.store_measurements(measurements)
                    total_measurements += stored_count
                    logger.info(f"Stored {stored_count} {parameter} measurements")
                
                # Update progress
                if progress_callback:
                    progress = int(((i + 1) / len(PRIMARY_PARAMETERS)) * 50)
                    progress_callback(progress, f"Completed {parameter} data fetch")
            
            # Calculate AQI for historical data
            if progress_callback:
                progress_callback(60, "Calculating historical AQI values...")
            
            self._calculate_historical_aqi(start_date, end_date, progress_callback)
            
            if progress_callback:
                progress_callback(100, f"Historical data fetch complete! {total_measurements} measurements stored.")
            
            logger.info(f"Historical data fetch completed. Total measurements: {total_measurements}")
            return True
            
        except Exception as e:
            logger.error(f"Historical data fetch failed: {e}")
            if progress_callback:
                progress_callback(-1, f"Error: {str(e)}")
            return False
    
    def _calculate_historical_aqi(self, start_date: datetime, end_date: datetime,
                                progress_callback: Callable[[int, str], None] = None):
        """Calculate AQI values for historical data."""
        try:
            # Get unique timestamps from measurements
            import pandas as pd
            
            # Group measurements by day and calculate daily AQI
            current_date = start_date
            total_days = (end_date - start_date).days
            processed_days = 0
            
            while current_date < end_date:
                day_end = current_date + timedelta(days=1)
                
                # Get measurements for this day
                measurements = self.database.get_latest_measurements(
                    city=self.city,
                    parameters=PRIMARY_PARAMETERS,
                    hours_back=24
                )
                
                # Filter measurements for current day
                day_measurements = [
                    m for m in measurements 
                    if current_date <= m.timestamp < day_end
                ]
                
                if day_measurements:
                    # Calculate AQI for this day
                    aqi_calc = self.aqi_calculator.calculate_aqi_from_measurements(
                        day_measurements, self.city, current_date
                    )
                    
                    if aqi_calc:
                        self.database.store_aqi_calculation(aqi_calc)
                
                current_date = day_end
                processed_days += 1
                
                # Update progress
                if progress_callback and processed_days % 30 == 0:  # Update every 30 days
                    progress = 60 + int((processed_days / total_days) * 30)  # 30% for AQI calculation
                    progress_callback(progress, f"Calculated AQI for {processed_days} days...")
                    
        except Exception as e:
            logger.error(f"Failed to calculate historical AQI: {e}")
    
    def fetch_latest_data(self) -> bool:
        """
        Fetch the latest air quality data.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.debug(f"Fetching latest data for {self.city}")
            
            # Fetch latest measurements
            measurements = self.api_client.get_latest_measurements(
                city=self.city,
                country=self.country,
                parameters=PRIMARY_PARAMETERS
            )
            
            if not measurements:
                logger.warning("No latest measurements retrieved")
                return False
            
            # Store measurements
            stored_count = self.database.store_measurements(measurements)
            
            # Calculate and store AQI
            aqi_calc = self.aqi_calculator.calculate_aqi_from_measurements(
                measurements, self.city
            )
            
            if aqi_calc:
                self.database.store_aqi_calculation(aqi_calc)
            
            # Update statistics
            self.last_fetch_time = datetime.now()
            self.fetch_count += 1
            
            # Notify status
            self._notify_status({
                'type': 'data_update',
                'timestamp': self.last_fetch_time,
                'measurements_stored': stored_count,
                'aqi_calculated': aqi_calc is not None,
                'current_aqi': aqi_calc.overall_aqi if aqi_calc else None
            })
            
            logger.info(f"Successfully fetched and stored {stored_count} measurements")
            return True
            
        except Exception as e:
            logger.error(f"Failed to fetch latest data: {e}")
            self.error_count += 1
            
            self._notify_status({
                'type': 'error',
                'timestamp': datetime.now(),
                'error_message': str(e),
                'error_count': self.error_count
            })
            
            return False
    
    def start_real_time_collection(self):
        """Start real-time data collection in a background thread."""
        if self.is_collecting:
            logger.warning("Real-time collection is already running")
            return
        
        self.is_collecting = True
        self.collection_thread = threading.Thread(
            target=self._collection_loop,
            daemon=True
        )
        self.collection_thread.start()
        
        logger.info("Real-time data collection started")
        
        self._notify_status({
            'type': 'collection_started',
            'timestamp': datetime.now(),
            'interval_minutes': FETCH_INTERVAL_MINUTES
        })
    
    def stop_real_time_collection(self):
        """Stop real-time data collection."""
        if not self.is_collecting:
            logger.warning("Real-time collection is not running")
            return
        
        self.is_collecting = False
        
        if self.collection_thread and self.collection_thread.is_alive():
            self.collection_thread.join(timeout=5)
        
        logger.info("Real-time data collection stopped")
        
        self._notify_status({
            'type': 'collection_stopped',
            'timestamp': datetime.now(),
            'total_fetches': self.fetch_count,
            'total_errors': self.error_count
        })
    
    def _collection_loop(self):
        """Main collection loop running in background thread."""
        logger.info(f"Starting collection loop with {FETCH_INTERVAL_MINUTES} minute intervals")
        
        while self.is_collecting:
            try:
                # Fetch latest data
                success = self.fetch_latest_data()
                
                if not success:
                    logger.warning("Failed to fetch data in collection loop")
                
                # Wait for next interval
                for _ in range(FETCH_INTERVAL_MINUTES * 60):  # Convert minutes to seconds
                    if not self.is_collecting:
                        break
                    time.sleep(1)
                    
            except Exception as e:
                logger.error(f"Error in collection loop: {e}")
                self.error_count += 1
                
                # Wait before retrying
                time.sleep(60)  # Wait 1 minute before retrying
        
        logger.info("Collection loop ended")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current status of the data collector.
        
        Returns:
            Dictionary with status information
        """
        return {
            'city': self.city,
            'country': self.country,
            'is_collecting': self.is_collecting,
            'last_fetch_time': self.last_fetch_time.isoformat() if self.last_fetch_time else None,
            'fetch_count': self.fetch_count,
            'error_count': self.error_count,
            'fetch_interval_minutes': FETCH_INTERVAL_MINUTES,
            'collection_thread_alive': self.collection_thread.is_alive() if self.collection_thread else False
        }
    
    def get_latest_aqi(self) -> Optional[Dict[str, Any]]:
        """
        Get the latest AQI calculation.
        
        Returns:
            Dictionary with AQI information or None
        """
        aqi_calc = self.database.get_latest_aqi(self.city)
        return aqi_calc.to_dict() if aqi_calc else None
    
    def export_data(self, output_path: str, start_date: datetime = None,
                   end_date: datetime = None) -> bool:
        """
        Export collected data to CSV file.
        
        Args:
            output_path: Path for output file
            start_date: Start date filter (optional)
            end_date: End date filter (optional)
            
        Returns:
            True if export successful, False otherwise
        """
        try:
            success = self.database.export_to_csv(
                output_path=output_path,
                city=self.city,
                start_date=start_date,
                end_date=end_date
            )
            
            if success:
                self._notify_status({
                    'type': 'export_complete',
                    'timestamp': datetime.now(),
                    'output_path': output_path
                })
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to export data: {e}")
            return False