"""
AQI (Air Quality Index) calculator using US EPA standards.
"""

import logging
from datetime import datetime
from typing import Dict, Optional, Tuple, List
import statistics

from config import AQI_BREAKPOINTS, AQI_CATEGORIES
from models import AirQualityMeasurement, AQICalculation

logger = logging.getLogger(__name__)

class AQICalculator:
    """
    Calculates Air Quality Index (AQI) values using US EPA standards.
    
    Supports PM2.5 and PM10 calculations with proper breakpoint handling
    and category classification.
    """
    
    def __init__(self):
        """Initialize the AQI calculator."""
        self.breakpoints = AQI_BREAKPOINTS
        self.categories = AQI_CATEGORIES
        
        logger.info("AQI calculator initialized with US EPA standards")
    
    def calculate_parameter_aqi(self, parameter: str, concentration: float) -> Optional[int]:
        """
        Calculate AQI for a specific parameter.
        
        Args:
            parameter: Parameter name (pm25, pm10, etc.)
            concentration: Pollutant concentration value
            
        Returns:
            AQI value or None if calculation fails
        """
        if parameter not in self.breakpoints:
            logger.warning(f"No AQI breakpoints defined for parameter: {parameter}")
            return None
        
        if concentration < 0:
            logger.warning(f"Invalid negative concentration: {concentration}")
            return None
        
        breakpoints = self.breakpoints[parameter]
        
        # Find the appropriate breakpoint range
        for bp_low, bp_high, aqi_low, aqi_high in breakpoints:
            if bp_low <= concentration <= bp_high:
                # Linear interpolation formula
                aqi = ((aqi_high - aqi_low) / (bp_high - bp_low)) * (concentration - bp_low) + aqi_low
                return round(aqi)
        
        # If concentration exceeds all breakpoints, return maximum AQI
        logger.warning(f"Concentration {concentration} exceeds maximum breakpoint for {parameter}")
        return 500  # Maximum AQI value
    
    def get_aqi_category(self, aqi_value: int) -> Dict[str, str]:
        """
        Get AQI category information for a given AQI value.
        
        Args:
            aqi_value: AQI value
            
        Returns:
            Dictionary with category, color, and description
        """
        for (low, high), category_info in self.categories.items():
            if low <= aqi_value <= high:
                return category_info
        
        # Default to hazardous if AQI exceeds all categories
        return {
            "category": "Hazardous",
            "color": "#7E0023",
            "description": "Health warnings of emergency conditions"
        }
    
    def calculate_aqi_from_measurements(self, measurements: List[AirQualityMeasurement],
                                     city: str, timestamp: datetime = None) -> Optional[AQICalculation]:
        """
        Calculate AQI from a list of measurements.
        
        Args:
            measurements: List of AirQualityMeasurement objects
            city: City name
            timestamp: Timestamp for the calculation (default: now)
            
        Returns:
            AQICalculation object or None if calculation fails
        """
        if not measurements:
            logger.warning("No measurements provided for AQI calculation")
            return None
        
        if timestamp is None:
            timestamp = datetime.now()
        
        # Group measurements by parameter
        param_values = {}
        for measurement in measurements:
            if measurement.parameter not in param_values:
                param_values[measurement.parameter] = []
            param_values[measurement.parameter].append(measurement.value)
        
        # Calculate average values for each parameter
        param_averages = {}
        for param, values in param_values.items():
            if values:
                param_averages[param] = statistics.mean(values)
        
        # Calculate AQI for each parameter
        pm25_value = param_averages.get('pm25')
        pm10_value = param_averages.get('pm10')
        
        pm25_aqi = None
        pm10_aqi = None
        
        if pm25_value is not None:
            pm25_aqi = self.calculate_parameter_aqi('pm25', pm25_value)
        
        if pm10_value is not None:
            pm10_aqi = self.calculate_parameter_aqi('pm10', pm10_value)
        
        # Determine overall AQI (maximum of all parameter AQIs)
        aqi_values = [aqi for aqi in [pm25_aqi, pm10_aqi] if aqi is not None]
        
        if not aqi_values:
            logger.warning("No valid AQI values calculated")
            return None
        
        overall_aqi = max(aqi_values)
        category_info = self.get_aqi_category(overall_aqi)
        
        return AQICalculation(
            timestamp=timestamp,
            city=city,
            pm25_value=pm25_value,
            pm10_value=pm10_value,
            pm25_aqi=pm25_aqi,
            pm10_aqi=pm10_aqi,
            overall_aqi=overall_aqi,
            category=category_info['category'],
            color=category_info['color'],
            description=category_info['description']
        )
    
    def calculate_aqi_from_values(self, pm25: float = None, pm10: float = None,
                                city: str = "Unknown", timestamp: datetime = None) -> Optional[AQICalculation]:
        """
        Calculate AQI from individual parameter values.
        
        Args:
            pm25: PM2.5 concentration
            pm10: PM10 concentration
            city: City name
            timestamp: Timestamp for the calculation (default: now)
            
        Returns:
            AQICalculation object or None if calculation fails
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        pm25_aqi = None
        pm10_aqi = None
        
        if pm25 is not None:
            pm25_aqi = self.calculate_parameter_aqi('pm25', pm25)
        
        if pm10 is not None:
            pm10_aqi = self.calculate_parameter_aqi('pm10', pm10)
        
        # Determine overall AQI (maximum of all parameter AQIs)
        aqi_values = [aqi for aqi in [pm25_aqi, pm10_aqi] if aqi is not None]
        
        if not aqi_values:
            logger.warning("No valid AQI values calculated")
            return None
        
        overall_aqi = max(aqi_values)
        category_info = self.get_aqi_category(overall_aqi)
        
        return AQICalculation(
            timestamp=timestamp,
            city=city,
            pm25_value=pm25,
            pm10_value=pm10,
            pm25_aqi=pm25_aqi,
            pm10_aqi=pm10_aqi,
            overall_aqi=overall_aqi,
            category=category_info['category'],
            color=category_info['color'],
            description=category_info['description']
        )
    
    def get_health_recommendations(self, aqi_value: int) -> List[str]:
        """
        Get health recommendations based on AQI value.
        
        Args:
            aqi_value: AQI value
            
        Returns:
            List of health recommendation strings
        """
        if aqi_value <= 50:
            return [
                "Air quality is good. Enjoy outdoor activities!",
                "No health precautions needed for the general public."
            ]
        elif aqi_value <= 100:
            return [
                "Air quality is acceptable for most people.",
                "Unusually sensitive individuals may experience minor symptoms."
            ]
        elif aqi_value <= 150:
            return [
                "Sensitive groups should limit prolonged outdoor exertion.",
                "People with heart or lung disease, older adults, and children should reduce outdoor activities."
            ]
        elif aqi_value <= 200:
            return [
                "Everyone should limit prolonged outdoor exertion.",
                "Sensitive groups should avoid outdoor activities.",
                "Consider wearing a mask when outdoors."
            ]
        elif aqi_value <= 300:
            return [
                "Everyone should avoid prolonged outdoor exertion.",
                "Sensitive groups should remain indoors.",
                "Consider using air purifiers indoors.",
                "Wear N95 masks when going outside."
            ]
        else:
            return [
                "Health alert: Everyone should avoid outdoor activities.",
                "Stay indoors with windows and doors closed.",
                "Use air purifiers and avoid outdoor exercise.",
                "Seek medical attention if experiencing symptoms."
            ]
    
    def compare_to_standards(self, aqi_value: int) -> Dict[str, str]:
        """
        Compare AQI value to international standards.
        
        Args:
            aqi_value: AQI value
            
        Returns:
            Dictionary with comparison information
        """
        comparisons = {
            "WHO_2021": "World Health Organization 2021 Guidelines",
            "EPA_NAAQS": "US EPA National Ambient Air Quality Standards",
            "EU_Standards": "European Union Air Quality Standards"
        }
        
        # Simplified comparison logic
        if aqi_value <= 50:
            status = "Meets all major international standards"
        elif aqi_value <= 100:
            status = "Exceeds WHO guidelines but meets EPA standards"
        elif aqi_value <= 150:
            status = "Exceeds WHO and some EPA standards"
        else:
            status = "Exceeds most international air quality standards"
        
        return {
            "status": status,
            "standards": comparisons
        }