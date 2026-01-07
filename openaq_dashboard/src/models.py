"""
Data models for the OpenAQ Air Quality Dashboard.
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any, List
import json

@dataclass
class AirQualityMeasurement:
    """Represents a single air quality measurement."""
    
    location_id: int
    location_name: str
    city: str
    country: str
    parameter: str
    value: float
    unit: str
    timestamp: datetime
    coordinates: Optional[Dict[str, float]] = None
    source_name: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AirQualityMeasurement':
        """Create instance from dictionary."""
        data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        return cls(**data)
    
    def to_csv_row(self) -> List[str]:
        """Convert to CSV row format."""
        return [
            str(self.location_id),
            self.location_name,
            self.city,
            self.country,
            self.parameter,
            str(self.value),
            self.unit,
            self.timestamp.isoformat(),
            json.dumps(self.coordinates) if self.coordinates else "",
            self.source_name or ""
        ]

@dataclass
class AQICalculation:
    """Represents calculated AQI values."""
    
    timestamp: datetime
    city: str
    pm25_value: Optional[float]
    pm10_value: Optional[float]
    pm25_aqi: Optional[int]
    pm10_aqi: Optional[int]
    overall_aqi: int
    category: str
    color: str
    description: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data

@dataclass
class LocationInfo:
    """Represents information about a monitoring location."""
    
    location_id: int
    name: str
    city: str
    country: str
    coordinates: Dict[str, float]
    parameters: List[str]
    source_name: str
    is_mobile: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

@dataclass
class DataSummary:
    """Represents summary statistics for air quality data."""
    
    city: str
    parameter: str
    total_measurements: int
    date_range_start: datetime
    date_range_end: datetime
    average_value: float
    min_value: float
    max_value: float
    median_value: float
    std_deviation: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['date_range_start'] = self.date_range_start.isoformat()
        data['date_range_end'] = self.date_range_end.isoformat()
        return data

@dataclass
class APIResponse:
    """Represents a response from the OpenAQ API."""
    
    success: bool
    data: List[Dict[str, Any]]
    total_count: int
    page: int
    limit: int
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)