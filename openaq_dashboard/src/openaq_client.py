"""
OpenAQ API Client for fetching real-world air quality data.
"""

import requests
import time
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urljoin

from config import (
    OPENAQ_BASE_URL, API_TIMEOUT, RETRY_ATTEMPTS, RETRY_DELAY,
    BATCH_SIZE, SUPPORTED_PARAMETERS, PRIMARY_PARAMETERS
)
from models import AirQualityMeasurement, LocationInfo, APIResponse

logger = logging.getLogger(__name__)

class OpenAQClient:
    """
    Client for interacting with the OpenAQ API.
    
    Provides methods to fetch real-time and historical air quality data
    with proper error handling and rate limiting.
    """
    
    def __init__(self):
        """Initialize the OpenAQ API client."""
        self.base_url = OPENAQ_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'AirQualityDashboard/1.0',
            'Accept': 'application/json'
        })
        
        logger.info("OpenAQ API client initialized")
    
    def _make_request(self, endpoint: str, params: Dict[str, Any] = None) -> APIResponse:
        """
        Make a request to the OpenAQ API with retry logic.
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            APIResponse object with the result
        """
        url = urljoin(self.base_url, endpoint)
        params = params or {}
        
        for attempt in range(RETRY_ATTEMPTS):
            try:
                logger.debug(f"Making request to {url} with params: {params}")
                
                response = self.session.get(
                    url, 
                    params=params, 
                    timeout=API_TIMEOUT
                )
                response.raise_for_status()
                
                data = response.json()
                
                return APIResponse(
                    success=True,
                    data=data.get('results', []),
                    total_count=data.get('meta', {}).get('found', 0),
                    page=params.get('page', 1),
                    limit=params.get('limit', 100)
                )
                
            except requests.exceptions.Timeout:
                logger.warning(f"Request timeout on attempt {attempt + 1}")
                if attempt < RETRY_ATTEMPTS - 1:
                    time.sleep(RETRY_DELAY)
                    continue
                return APIResponse(
                    success=False,
                    data=[],
                    total_count=0,
                    page=0,
                    limit=0,
                    error_message="Request timeout after multiple attempts"
                )
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed on attempt {attempt + 1}: {e}")
                if attempt < RETRY_ATTEMPTS - 1:
                    time.sleep(RETRY_DELAY)
                    continue
                return APIResponse(
                    success=False,
                    data=[],
                    total_count=0,
                    page=0,
                    limit=0,
                    error_message=f"Request failed: {str(e)}"
                )
                
            except Exception as e:
                logger.error(f"Unexpected error on attempt {attempt + 1}: {e}")
                return APIResponse(
                    success=False,
                    data=[],
                    total_count=0,
                    page=0,
                    limit=0,
                    error_message=f"Unexpected error: {str(e)}"
                )
        
        return APIResponse(
            success=False,
            data=[],
            total_count=0,
            page=0,
            limit=0,
            error_message="All retry attempts failed"
        )
    
    def search_locations(self, city: str, country: str = None) -> List[LocationInfo]:
        """
        Search for monitoring locations in a city.
        
        Args:
            city: City name to search for
            country: Country code (optional)
            
        Returns:
            List of LocationInfo objects
        """
        params = {
            'city': city,
            'limit': 100,
            'order_by': 'lastUpdated',
            'sort': 'desc'
        }
        
        if country:
            params['country'] = country
        
        response = self._make_request('/locations', params)
        
        if not response.success:
            logger.error(f"Failed to search locations: {response.error_message}")
            return []
        
        locations = []
        for location_data in response.data:
            try:
                location = LocationInfo(
                    location_id=location_data['id'],
                    name=location_data['name'],
                    city=location_data['city'],
                    country=location_data['country'],
                    coordinates=location_data.get('coordinates', {}),
                    parameters=location_data.get('parameters', []),
                    source_name=location_data.get('sourceName', ''),
                    is_mobile=location_data.get('isMobile', False)
                )
                locations.append(location)
            except KeyError as e:
                logger.warning(f"Skipping location due to missing field: {e}")
                continue
        
        logger.info(f"Found {len(locations)} locations in {city}")
        return locations
    
    def get_latest_measurements(self, city: str, country: str = None, 
                              parameters: List[str] = None) -> List[AirQualityMeasurement]:
        """
        Get the latest air quality measurements for a city.
        
        Args:
            city: City name
            country: Country code (optional)
            parameters: List of parameters to fetch (default: PRIMARY_PARAMETERS)
            
        Returns:
            List of AirQualityMeasurement objects
        """
        if parameters is None:
            parameters = PRIMARY_PARAMETERS
        
        measurements = []
        
        for parameter in parameters:
            params = {
                'city': city,
                'parameter': parameter,
                'limit': 100,
                'order_by': 'datetime',
                'sort': 'desc',
                'date_from': (datetime.now() - timedelta(hours=24)).isoformat()
            }
            
            if country:
                params['country'] = country
            
            response = self._make_request('/measurements', params)
            
            if not response.success:
                logger.error(f"Failed to get latest {parameter} measurements: {response.error_message}")
                continue
            
            for measurement_data in response.data:
                try:
                    measurement = self._parse_measurement(measurement_data)
                    measurements.append(measurement)
                except Exception as e:
                    logger.warning(f"Failed to parse measurement: {e}")
                    continue
        
        logger.info(f"Retrieved {len(measurements)} latest measurements for {city}")
        return measurements
    
    def get_historical_data(self, city: str, country: str = None,
                           start_date: datetime = None, end_date: datetime = None,
                           parameters: List[str] = None) -> List[AirQualityMeasurement]:
        """
        Get historical air quality data for a city.
        
        Args:
            city: City name
            country: Country code (optional)
            start_date: Start date for historical data
            end_date: End date for historical data
            parameters: List of parameters to fetch (default: PRIMARY_PARAMETERS)
            
        Returns:
            List of AirQualityMeasurement objects
        """
        if parameters is None:
            parameters = PRIMARY_PARAMETERS
        
        if start_date is None:
            start_date = datetime.now() - timedelta(days=365 * 5)  # 5 years ago
        
        if end_date is None:
            end_date = datetime.now()
        
        measurements = []
        
        for parameter in parameters:
            logger.info(f"Fetching historical {parameter} data for {city}")
            
            # Fetch data in batches to handle large datasets
            current_date = start_date
            batch_days = 30  # Fetch 30 days at a time
            
            while current_date < end_date:
                batch_end = min(current_date + timedelta(days=batch_days), end_date)
                
                params = {
                    'city': city,
                    'parameter': parameter,
                    'limit': BATCH_SIZE,
                    'date_from': current_date.isoformat(),
                    'date_to': batch_end.isoformat(),
                    'order_by': 'datetime',
                    'sort': 'asc'
                }
                
                if country:
                    params['country'] = country
                
                response = self._make_request('/measurements', params)
                
                if not response.success:
                    logger.error(f"Failed to get historical {parameter} data for {current_date}: {response.error_message}")
                    current_date = batch_end
                    continue
                
                batch_measurements = []
                for measurement_data in response.data:
                    try:
                        measurement = self._parse_measurement(measurement_data)
                        batch_measurements.append(measurement)
                    except Exception as e:
                        logger.warning(f"Failed to parse measurement: {e}")
                        continue
                
                measurements.extend(batch_measurements)
                logger.info(f"Retrieved {len(batch_measurements)} measurements for {current_date.date()}")
                
                current_date = batch_end
                
                # Rate limiting - small delay between requests
                time.sleep(0.1)
        
        logger.info(f"Retrieved {len(measurements)} total historical measurements for {city}")
        return measurements
    
    def _parse_measurement(self, data: Dict[str, Any]) -> AirQualityMeasurement:
        """
        Parse measurement data from API response.
        
        Args:
            data: Raw measurement data from API
            
        Returns:
            AirQualityMeasurement object
        """
        return AirQualityMeasurement(
            location_id=data['locationId'],
            location_name=data['location'],
            city=data['city'],
            country=data['country'],
            parameter=data['parameter'],
            value=float(data['value']),
            unit=data['unit'],
            timestamp=datetime.fromisoformat(data['date']['utc'].replace('Z', '+00:00')),
            coordinates=data.get('coordinates'),
            source_name=data.get('sourceName')
        )
    
    def test_connection(self) -> Tuple[bool, str]:
        """
        Test the connection to the OpenAQ API.
        
        Returns:
            Tuple of (success, message)
        """
        try:
            response = self._make_request('/locations', {'limit': 1})
            
            if response.success:
                return True, "Successfully connected to OpenAQ API"
            else:
                return False, f"API connection failed: {response.error_message}"
                
        except Exception as e:
            return False, f"Connection test failed: {str(e)}"
    
    def get_available_cities(self, country: str = None, limit: int = 100) -> List[str]:
        """
        Get list of available cities with air quality data.
        
        Args:
            country: Country code to filter by (optional)
            limit: Maximum number of cities to return
            
        Returns:
            List of city names
        """
        params = {
            'limit': limit,
            'order_by': 'count',
            'sort': 'desc'
        }
        
        if country:
            params['country'] = country
        
        response = self._make_request('/cities', params)
        
        if not response.success:
            logger.error(f"Failed to get available cities: {response.error_message}")
            return []
        
        cities = [city_data['city'] for city_data in response.data]
        logger.info(f"Found {len(cities)} available cities")
        
        return cities