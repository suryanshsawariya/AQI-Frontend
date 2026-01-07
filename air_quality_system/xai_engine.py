"""
XAI Engine Module for explainable AI using SHAP and LIME.

This module provides explanations for AQI predictions and control actions,
helping users understand the reasoning behind system decisions.
"""

import numpy as np
from datetime import datetime
from typing import Optional, Dict, List, Tuple, Any
import json

# Handle SHAP import gracefully
try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False
    shap = None

# Handle LIME import gracefully  
try:
    import lime
    import lime.lime_tabular
    LIME_AVAILABLE = True
except ImportError:
    LIME_AVAILABLE = False
    lime = None

from .models import Prediction, SensorReading, Explanation
from .utils import get_logger, XAIError

logger = get_logger(__name__)


class XAIEngine:
    """
    Explainable AI engine using SHAP and LIME for prediction explanations.
    
    Implements Requirements:
    - 5.1: Explanations for each AQI prediction showing contributing factors
    - 5.2: Control action explanations linking sensor readings to decisions
    - 5.3: Feature importance ranking for different pollutants and meteorological factors
    - 5.4: Human-readable explanations accessible through user interface
    - 5.5: Uncertainty factor highlighting when confidence < 70%
    """
    
    def __init__(self, feature_names: Optional[List[str]] = None):
        """
        Initialize the XAI engine.
        
        Args:
            feature_names: Names of input features for explanations
        """
        self.feature_names = feature_names or [
            'PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3',
            'Temperature', 'Humidity', 'Wind Speed'
        ]
        
        # SHAP explainer (will be initialized when needed)
        self.shap_explainer = None
        self.shap_background_data = None
        
        # LIME explainer (will be initialized when needed)
        self.lime_explainer = None
        
        # Historical data for explanations
        self.historical_predictions: List[Dict] = []
        self.feature_importance_history: List[Dict] = []
        
        logger.info("XAIEngine initialized for explainable predictions")
    
    def initialize_shap_explainer(self, model, background_data: np.ndarray) -> None:
        """
        Initialize SHAP explainer with background data.
        
        Args:
            model: Trained model for explanations
            background_data: Background dataset for SHAP baseline
            
        Implements Requirement 5.1, 5.3
        """
        if not SHAP_AVAILABLE:
            logger.warning("SHAP not available, using fallback explanations")
            return
        
        try:
            # Store background data
            self.shap_background_data = background_data
            
            # Initialize appropriate SHAP explainer based on model type
            if hasattr(model, 'predict'):
                # For sklearn-like models
                self.shap_explainer = shap.Explainer(model, background_data)
            else:
                # For deep learning models, use DeepExplainer or KernelExplainer
                self.shap_explainer = shap.KernelExplainer(model, background_data)
            
            logger.info("SHAP explainer initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize SHAP explainer: {e}")
            self.shap_explainer = None
    
    def initialize_lime_explainer(self, training_data: np.ndarray, 
                                 feature_names: Optional[List[str]] = None) -> None:
        """
        Initialize LIME explainer with training data.
        
        Args:
            training_data: Training dataset for LIME
            feature_names: Names of features
            
        Implements Requirement 5.2, 5.4
        """
        if not LIME_AVAILABLE:
            logger.warning("LIME not available, using fallback explanations")
            return
        
        try:
            feature_names = feature_names or self.feature_names
            
            self.lime_explainer = lime.lime_tabular.LimeTabularExplainer(
                training_data,
                feature_names=feature_names,
                class_names=['AQI'],
                mode='regression',
                discretize_continuous=True
            )
            
            logger.info("LIME explainer initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LIME explainer: {e}")
            self.lime_explainer = None
    
    def explain_prediction(self, prediction: Prediction, data: SensorReading, 
                          model=None) -> Optional[Explanation]:
        """
        Generate comprehensive explanation for a prediction.
        
        Args:
            prediction: Prediction to explain
            data: Sensor data used for prediction
            model: Model used for prediction (optional)
            
        Returns:
            Explanation object with SHAP values, LIME explanation, and human-readable text
            
        Implements Requirements 5.1, 5.2, 5.4, 5.5
        """
        try:
            # Extract feature values
            feature_values = self._extract_feature_values(data)
            
            # Generate SHAP explanation
            shap_values = self._generate_shap_explanation(feature_values, model)
            
            # Generate LIME explanation
            lime_explanation = self._generate_lime_explanation(feature_values, model)
            
            # Calculate feature importance
            feature_importance = self._calculate_feature_importance(shap_values, feature_values)
            
            # Generate human-readable explanation
            human_readable = self._generate_human_explanation(
                prediction, data, feature_importance, shap_values
            )
            
            # Identify confidence factors
            confidence_factors = self._identify_confidence_factors(prediction, data, feature_importance)
            
            # Create explanation object
            explanation = Explanation(
                prediction_id=f"pred_{prediction.timestamp.strftime('%Y%m%d_%H%M%S')}",
                shap_values=shap_values,
                lime_explanation=lime_explanation,
                feature_importance=feature_importance,
                human_readable=human_readable,
                confidence_factors=confidence_factors
            )
            
            # Store for historical analysis
            self._store_explanation_history(explanation, prediction)
            
            logger.debug(f"Generated explanation for prediction {explanation.prediction_id}")
            return explanation
            
        except Exception as e:
            logger.error(f"Failed to generate explanation: {e}")
            return self._generate_fallback_explanation(prediction, data)
    
    def _extract_feature_values(self, data: SensorReading) -> np.ndarray:
        """Extract feature values from sensor reading."""
        return np.array([
            data.pm25,
            data.pm10,
            data.no2,
            data.so2,
            data.co,
            data.o3,
            data.temperature,
            data.humidity,
            data.wind_speed
        ])
    
    def _generate_shap_explanation(self, feature_values: np.ndarray, model=None) -> Dict[str, float]:
        """
        Generate SHAP-based explanation.
        
        Args:
            feature_values: Input feature values
            model: Model for explanation
            
        Returns:
            Dictionary of SHAP values for each feature
        """
        if not SHAP_AVAILABLE or self.shap_explainer is None:
            return self._generate_fallback_shap_values(feature_values)
        
        try:
            # Reshape for SHAP if needed
            if len(feature_values.shape) == 1:
                feature_values = feature_values.reshape(1, -1)
            
            # Get SHAP values
            shap_values = self.shap_explainer.shap_values(feature_values)
            
            # Convert to dictionary
            if isinstance(shap_values, list):
                shap_values = shap_values[0]  # For multi-output models
            
            shap_dict = {}
            for i, feature_name in enumerate(self.feature_names):
                if i < len(shap_values[0]):
                    shap_dict[feature_name] = float(shap_values[0][i])
                else:
                    shap_dict[feature_name] = 0.0
            
            return shap_dict
            
        except Exception as e:
            logger.warning(f"SHAP explanation failed: {e}, using fallback")
            return self._generate_fallback_shap_values(feature_values)
    
    def _generate_fallback_shap_values(self, feature_values: np.ndarray) -> Dict[str, float]:
        """Generate fallback SHAP values when SHAP is not available."""
        # Simple heuristic-based importance
        shap_dict = {}
        
        # PM2.5 and PM10 are typically most important for AQI
        shap_dict['PM2.5'] = feature_values[0] * 0.3 if feature_values[0] > 25 else feature_values[0] * 0.1
        shap_dict['PM10'] = feature_values[1] * 0.25 if feature_values[1] > 50 else feature_values[1] * 0.08
        shap_dict['O3'] = feature_values[5] * 0.2 if feature_values[5] > 70 else feature_values[5] * 0.05
        shap_dict['NO2'] = feature_values[2] * 0.15 if feature_values[2] > 40 else feature_values[2] * 0.03
        shap_dict['SO2'] = feature_values[3] * 0.1 if feature_values[3] > 20 else feature_values[3] * 0.02
        shap_dict['CO'] = feature_values[4] * 0.05 if feature_values[4] > 2 else feature_values[4] * 0.01
        
        # Meteorological factors have smaller but important effects
        shap_dict['Temperature'] = (feature_values[6] - 20) * 0.02  # Deviation from 20°C
        shap_dict['Humidity'] = (feature_values[7] - 50) * 0.01  # Deviation from 50%
        shap_dict['Wind Speed'] = -feature_values[8] * 0.05  # Higher wind speed reduces pollution
        
        return shap_dict
    
    def _generate_lime_explanation(self, feature_values: np.ndarray, model=None) -> str:
        """
        Generate LIME-based explanation.
        
        Args:
            feature_values: Input feature values
            model: Model for explanation
            
        Returns:
            LIME explanation as text
        """
        if not LIME_AVAILABLE or self.lime_explainer is None:
            return self._generate_fallback_lime_explanation(feature_values)
        
        try:
            # Generate LIME explanation
            explanation = self.lime_explainer.explain_instance(
                feature_values,
                model.predict if model else lambda x: np.array([50.0]),  # Fallback prediction
                num_features=len(self.feature_names)
            )
            
            # Convert to text
            lime_text = "LIME Local Explanation:\n"
            for feature, importance in explanation.as_list():
                lime_text += f"- {feature}: {importance:.3f}\n"
            
            return lime_text
            
        except Exception as e:
            logger.warning(f"LIME explanation failed: {e}, using fallback")
            return self._generate_fallback_lime_explanation(feature_values)
    
    def _generate_fallback_lime_explanation(self, feature_values: np.ndarray) -> str:
        """Generate fallback LIME explanation when LIME is not available."""
        explanation = "Local Feature Analysis:\n"
        
        for i, (feature_name, value) in enumerate(zip(self.feature_names, feature_values)):
            if feature_name in ['PM2.5', 'PM10']:
                if value > 35:
                    impact = "HIGH negative impact"
                elif value > 15:
                    impact = "MODERATE negative impact"
                else:
                    impact = "LOW impact"
            elif feature_name == 'O3':
                if value > 70:
                    impact = "HIGH negative impact"
                elif value > 50:
                    impact = "MODERATE negative impact"
                else:
                    impact = "LOW impact"
            elif feature_name == 'Wind Speed':
                if value > 3:
                    impact = "POSITIVE impact (disperses pollution)"
                elif value < 1:
                    impact = "NEGATIVE impact (stagnant air)"
                else:
                    impact = "NEUTRAL impact"
            else:
                impact = "MODERATE impact"
            
            explanation += f"- {feature_name} ({value:.1f}): {impact}\n"
        
        return explanation
    
    def _calculate_feature_importance(self, shap_values: Dict[str, float], 
                                    feature_values: np.ndarray) -> List[Tuple[str, float]]:
        """
        Calculate and rank feature importance.
        
        Args:
            shap_values: SHAP values for features
            feature_values: Raw feature values
            
        Returns:
            List of (feature_name, importance) tuples sorted by importance
            
        Implements Requirement 5.3
        """
        importance_list = []
        
        for feature_name, shap_value in shap_values.items():
            # Use absolute SHAP value as importance
            importance = abs(shap_value)
            importance_list.append((feature_name, importance))
        
        # Sort by importance (descending)
        importance_list.sort(key=lambda x: x[1], reverse=True)
        
        return importance_list
    
    def _generate_human_explanation(self, prediction: Prediction, data: SensorReading,
                                   feature_importance: List[Tuple[str, float]],
                                   shap_values: Dict[str, float]) -> str:
        """
        Generate human-readable explanation.
        
        Args:
            prediction: The prediction being explained
            data: Sensor data used
            feature_importance: Ranked feature importance
            shap_values: SHAP values for context
            
        Returns:
            Human-readable explanation text
            
        Implements Requirement 5.4
        """
        explanation = f"AQI Prediction Explanation\n"
        explanation += f"========================\n\n"
        
        explanation += f"Predicted AQI: {prediction.aqi_value:.1f} ({prediction.aqi_category.value})\n"
        explanation += f"Confidence: {prediction.confidence:.1%}\n"
        explanation += f"Forecast: {prediction.forecast_horizon} hour(s) ahead\n\n"
        
        # Top contributing factors
        explanation += "Top Contributing Factors:\n"
        for i, (feature, importance) in enumerate(feature_importance[:3]):
            feature_value = getattr(data, feature.lower().replace('.', '').replace(' ', '_'), 0)
            shap_val = shap_values.get(feature, 0)
            
            direction = "increasing" if shap_val > 0 else "decreasing"
            explanation += f"{i+1}. {feature} ({feature_value:.1f}): {direction} AQI by {abs(shap_val):.1f} points\n"
        
        explanation += "\n"
        
        # Interpretation based on AQI category
        if prediction.aqi_category.value == "Good":
            explanation += "Air quality is satisfactory with little to no health risk.\n"
        elif prediction.aqi_category.value == "Moderate":
            explanation += "Air quality is acceptable, but sensitive individuals may experience minor issues.\n"
        elif prediction.aqi_category.value == "Unhealthy for Sensitive Groups":
            explanation += "Sensitive groups (children, elderly, people with respiratory conditions) may experience health effects.\n"
        elif prediction.aqi_category.value == "Unhealthy":
            explanation += "Everyone may experience health effects; sensitive groups may experience more serious effects.\n"
        elif prediction.aqi_category.value == "Very Unhealthy":
            explanation += "Health alert: everyone may experience serious health effects.\n"
        else:  # Hazardous
            explanation += "Health warning: emergency conditions affecting the entire population.\n"
        
        # Weather influence
        explanation += f"\nWeather Conditions:\n"
        explanation += f"- Temperature: {data.temperature:.1f}°C\n"
        explanation += f"- Humidity: {data.humidity:.1f}%\n"
        explanation += f"- Wind Speed: {data.wind_speed:.1f} m/s\n"
        
        if data.wind_speed < 1:
            explanation += "Low wind speed may lead to pollutant accumulation.\n"
        elif data.wind_speed > 5:
            explanation += "High wind speed helps disperse pollutants.\n"
        
        return explanation
    
    def _identify_confidence_factors(self, prediction: Prediction, data: SensorReading,
                                   feature_importance: List[Tuple[str, float]]) -> List[str]:
        """
        Identify factors affecting prediction confidence.
        
        Args:
            prediction: The prediction
            data: Sensor data
            feature_importance: Feature importance ranking
            
        Returns:
            List of confidence factors
            
        Implements Requirement 5.5
        """
        confidence_factors = []
        
        # Low confidence factors
        if prediction.confidence < 0.7:
            confidence_factors.append("Low prediction confidence detected")
            
            # Check for sensor issues
            failed_sensors = [sensor for sensor, status in data.sensor_status.items() if not status]
            if failed_sensors:
                confidence_factors.append(f"Sensor failures: {', '.join(failed_sensors)}")
            
            # Check for unusual readings
            if data.pm25 > 100 or data.pm10 > 150:
                confidence_factors.append("Extremely high particulate matter readings")
            
            if data.o3 > 150:
                confidence_factors.append("Unusually high ozone levels")
            
            # Check for conflicting indicators
            if data.wind_speed > 5 and (data.pm25 > 50 or data.pm10 > 75):
                confidence_factors.append("High wind speed with high PM levels (unusual combination)")
        
        # High confidence factors
        else:
            confidence_factors.append("High prediction confidence")
            
            # Check for consistent patterns
            working_sensors = sum(1 for status in data.sensor_status.values() if status)
            if working_sensors >= 8:
                confidence_factors.append("All sensors functioning normally")
            
            # Check for typical patterns
            if 10 <= data.pm25 <= 50 and 15 <= data.pm10 <= 75:
                confidence_factors.append("Pollutant levels within typical ranges")
        
        return confidence_factors
    
    def _generate_fallback_explanation(self, prediction: Prediction, 
                                     data: SensorReading) -> Explanation:
        """Generate fallback explanation when full XAI is not available."""
        feature_values = self._extract_feature_values(data)
        shap_values = self._generate_fallback_shap_values(feature_values)
        feature_importance = self._calculate_feature_importance(shap_values, feature_values)
        
        human_readable = f"Basic AQI Explanation:\n"
        human_readable += f"Predicted AQI: {prediction.aqi_value:.1f} ({prediction.aqi_category.value})\n"
        human_readable += f"Primary factors: PM2.5={data.pm25:.1f}, PM10={data.pm10:.1f}, O3={data.o3:.1f}\n"
        
        return Explanation(
            prediction_id=f"fallback_{prediction.timestamp.strftime('%Y%m%d_%H%M%S')}",
            shap_values=shap_values,
            lime_explanation="Fallback explanation (LIME not available)",
            feature_importance=feature_importance,
            human_readable=human_readable,
            confidence_factors=["Using simplified explanation method"]
        )
    
    def _store_explanation_history(self, explanation: Explanation, prediction: Prediction) -> None:
        """Store explanation for historical analysis."""
        history_entry = {
            'timestamp': prediction.timestamp.isoformat(),
            'prediction_id': explanation.prediction_id,
            'aqi_value': prediction.aqi_value,
            'confidence': prediction.confidence,
            'top_features': explanation.get_top_features(3),
            'shap_values': explanation.shap_values
        }
        
        self.historical_predictions.append(history_entry)
        
        # Keep only recent history (last 1000 predictions)
        if len(self.historical_predictions) > 1000:
            self.historical_predictions = self.historical_predictions[-1000:]
    
    def get_feature_importance(self) -> Dict[str, float]:
        """
        Get global feature importance across all recent predictions.
        
        Returns:
            Dictionary of average feature importance
            
        Implements Requirement 5.3
        """
        if not self.historical_predictions:
            return {feature: 0.0 for feature in self.feature_names}
        
        # Calculate average importance across recent predictions
        feature_sums = {feature: 0.0 for feature in self.feature_names}
        count = 0
        
        for entry in self.historical_predictions[-100:]:  # Last 100 predictions
            shap_values = entry.get('shap_values', {})
            for feature in self.feature_names:
                if feature in shap_values:
                    feature_sums[feature] += abs(shap_values[feature])
            count += 1
        
        # Calculate averages
        if count > 0:
            return {feature: total / count for feature, total in feature_sums.items()}
        else:
            return feature_sums
    
    def generate_temporal_analysis(self, hours_back: int = 24) -> Dict[str, Any]:
        """
        Generate temporal analysis of feature importance.
        
        Args:
            hours_back: Hours of history to analyze
            
        Returns:
            Dictionary with temporal analysis results
            
        Implements Requirement 5.3
        """
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        recent_predictions = [
            entry for entry in self.historical_predictions
            if datetime.fromisoformat(entry['timestamp']) >= cutoff_time
        ]
        
        if not recent_predictions:
            return {'error': 'No recent predictions available'}
        
        # Analyze trends
        analysis = {
            'time_period': f"Last {hours_back} hours",
            'prediction_count': len(recent_predictions),
            'average_aqi': sum(p['aqi_value'] for p in recent_predictions) / len(recent_predictions),
            'average_confidence': sum(p['confidence'] for p in recent_predictions) / len(recent_predictions),
            'feature_trends': {}
        }
        
        # Calculate feature importance trends
        for feature in self.feature_names:
            values = []
            for entry in recent_predictions:
                shap_values = entry.get('shap_values', {})
                if feature in shap_values:
                    values.append(abs(shap_values[feature]))
            
            if values:
                analysis['feature_trends'][feature] = {
                    'average_importance': sum(values) / len(values),
                    'max_importance': max(values),
                    'min_importance': min(values)
                }
        
        return analysis
    
    def rank_contributing_factors(self, prediction: Prediction) -> List[Dict[str, Any]]:
        """
        Rank contributing factors for a prediction.
        
        Args:
            prediction: Prediction to analyze
            
        Returns:
            List of ranked contributing factors with details
        """
        factors = []
        
        for factor in prediction.contributing_factors:
            # Assign importance scores based on factor type
            if "PM2.5" in factor or "PM10" in factor:
                importance = 0.9
                category = "Particulate Matter"
            elif "Ozone" in factor or "O3" in factor:
                importance = 0.8
                category = "Ozone"
            elif "NO2" in factor:
                importance = 0.7
                category = "Nitrogen Dioxide"
            elif "Humidity" in factor:
                importance = 0.4
                category = "Weather"
            elif "Wind" in factor:
                importance = 0.5
                category = "Weather"
            else:
                importance = 0.3
                category = "Other"
            
            factors.append({
                'factor': factor,
                'importance': importance,
                'category': category
            })
        
        # Sort by importance
        factors.sort(key=lambda x: x['importance'], reverse=True)
        
        return factors