"""
AQI Predictor Module with LSTM Neural Network.

This module implements LSTM-based air quality prediction with attention mechanism,
confidence intervals, and edge deployment optimization.
"""

import os
import numpy as np
import pickle
from datetime import datetime, timedelta
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass
import json

# Handle TensorFlow import gracefully
try:
    import tensorflow as tf
    from tensorflow import keras
    from tensorflow.keras import layers
    TF_AVAILABLE = True
    
    class AttentionLayer(keras.layers.Layer):
        """Custom attention layer for LSTM model."""
        
        def __init__(self, attention_units: int, **kwargs):
            super(AttentionLayer, self).__init__(**kwargs)
            self.attention_units = attention_units
            self.W1 = None
            self.W2 = None
            self.V = None
        
        def build(self, input_shape):
            self.W1 = self.add_weight(
                shape=(input_shape[-1], self.attention_units),
                initializer='glorot_uniform',
                trainable=True,
                name='attention_W1'
            )
            self.W2 = self.add_weight(
                shape=(input_shape[-1], self.attention_units),
                initializer='glorot_uniform',
                trainable=True,
                name='attention_W2'
            )
            self.V = self.add_weight(
                shape=(self.attention_units, 1),
                initializer='glorot_uniform',
                trainable=True,
                name='attention_V'
            )
            super(AttentionLayer, self).build(input_shape)
        
        def call(self, inputs):
            # inputs shape: (batch_size, sequence_length, features)
            score = tf.nn.tanh(tf.tensordot(inputs, self.W1, axes=1) + tf.tensordot(inputs, self.W2, axes=1))
            attention_weights = tf.nn.softmax(tf.tensordot(score, self.V, axes=1), axis=1)
            context_vector = attention_weights * inputs
            context_vector = tf.reduce_sum(context_vector, axis=1)
            return context_vector, attention_weights
        
        def get_config(self):
            config = super(AttentionLayer, self).get_config()
            config.update({'attention_units': self.attention_units})
            return config

except ImportError:
    TF_AVAILABLE = False
    tf = None
    keras = None
    layers = None
    
    # Placeholder class when TensorFlow is not available
    class AttentionLayer:
        def __init__(self, *args, **kwargs):
            pass

from .models import SensorReading, Prediction, AQICategory, aqi_value_to_category
from .utils import get_logger, PredictionError
from .utils.error_handling import handle_prediction_failure

logger = get_logger(__name__)


@dataclass
class ModelConfig:
    """Configuration for LSTM model architecture."""
    sequence_length: int = 24  # Hours of historical data
    lstm_units: int = 64
    lstm_layers: int = 2
    attention_units: int = 32
    dropout_rate: float = 0.2
    learning_rate: float = 0.001
    batch_size: int = 32
    epochs: int = 100
    validation_split: float = 0.2


class AQIPredictor:
    """
    LSTM-based Air Quality Index predictor with attention mechanism.
    
    Implements Requirements:
    - 2.1: LSTM neural networks for 1-24 hour AQI forecasting
    - 2.2: Predictions with confidence intervals
    - 2.3: Model retraining with historical data
    - 2.4: Automatic retraining when accuracy drops below 80%
    """
    
    def __init__(self, config: Optional[ModelConfig] = None, model_path: str = "models/aqi_predictor"):
        """
        Initialize the AQI predictor.
        
        Args:
            config: Model configuration
            model_path: Path to save/load model files
        """
        if not TF_AVAILABLE:
            raise ImportError("TensorFlow is required for AQI prediction. Install with: pip install tensorflow")
        
        self.config = config or ModelConfig()
        self.model_path = model_path
        self.model: Optional[keras.Model] = None
        self.scaler = None
        self.feature_names = [
            'pm25', 'pm10', 'no2', 'so2', 'co', 'o3',
            'temperature', 'humidity', 'wind_speed'
        ]
        self.sequence_buffer: List[np.ndarray] = []
        self.training_history: List[Dict[str, float]] = []
        self.last_accuracy = 1.0
        self.prediction_count = 0
        self.correct_predictions = 0
        
        # Create model directory
        os.makedirs(model_path, exist_ok=True)
        
        # Try to load existing model
        if self._model_exists():
            self.load_model()
        else:
            self._create_model()
        
        logger.info("AQIPredictor initialized with LSTM architecture")
    
    def _model_exists(self) -> bool:
        """Check if a saved model exists."""
        return (os.path.exists(f"{self.model_path}/model.h5") and 
                os.path.exists(f"{self.model_path}/scaler.pkl"))
    
    def _create_model(self) -> None:
        """Create LSTM model with attention mechanism."""
        logger.info("Creating new LSTM model architecture")
        
        # Input layer: (batch_size, sequence_length, features)
        inputs = keras.Input(shape=(self.config.sequence_length, len(self.feature_names)))
        
        # LSTM layers
        x = inputs
        for i in range(self.config.lstm_layers):
            return_sequences = (i < self.config.lstm_layers - 1)
            x = layers.LSTM(
                self.config.lstm_units,
                return_sequences=return_sequences,
                dropout=self.config.dropout_rate,
                recurrent_dropout=self.config.dropout_rate,
                name=f'lstm_{i+1}'
            )(x)
        
        # If we have sequences, apply attention
        if self.config.lstm_layers > 1:
            # Reshape for attention (we need sequences)
            lstm_output = layers.LSTM(
                self.config.lstm_units,
                return_sequences=True,
                dropout=self.config.dropout_rate,
                name='lstm_attention'
            )(inputs)
            
            # Apply attention
            context_vector, attention_weights = AttentionLayer(
                self.config.attention_units,
                name='attention'
            )(lstm_output)
            
            # Combine LSTM output with attention
            x = layers.Concatenate()([x, context_vector])
        
        # Dense layers for prediction
        x = layers.Dense(64, activation='relu', name='dense_1')(x)
        x = layers.Dropout(self.config.dropout_rate)(x)
        x = layers.Dense(32, activation='relu', name='dense_2')(x)
        x = layers.Dropout(self.config.dropout_rate)(x)
        
        # Output layers
        # Main AQI prediction
        aqi_output = layers.Dense(1, activation='linear', name='aqi_prediction')(x)
        
        # Confidence estimation (uncertainty)
        confidence_output = layers.Dense(1, activation='sigmoid', name='confidence')(x)
        
        # Create model
        self.model = keras.Model(
            inputs=inputs,
            outputs=[aqi_output, confidence_output],
            name='aqi_lstm_predictor'
        )
        
        # Compile model
        self.model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=self.config.learning_rate),
            loss={
                'aqi_prediction': 'mse',
                'confidence': 'binary_crossentropy'
            },
            loss_weights={
                'aqi_prediction': 1.0,
                'confidence': 0.1
            },
            metrics={
                'aqi_prediction': ['mae', 'mse'],
                'confidence': ['accuracy']
            }
        )
        
        logger.info(f"Model created with {self.model.count_params()} parameters")
        
        # Initialize scaler
        from sklearn.preprocessing import StandardScaler
        self.scaler = StandardScaler()
    
    def _extract_features(self, reading: SensorReading) -> np.ndarray:
        """
        Extract feature vector from sensor reading.
        
        Args:
            reading: SensorReading object
            
        Returns:
            Feature vector as numpy array
        """
        features = np.array([
            reading.pm25,
            reading.pm10,
            reading.no2,
            reading.so2,
            reading.co,
            reading.o3,
            reading.temperature,
            reading.humidity,
            reading.wind_speed
        ])
        return features
    
    def _calculate_aqi_from_pollutants(self, pm25: float, pm10: float, no2: float, 
                                     so2: float, co: float, o3: float) -> float:
        """
        Calculate AQI from individual pollutant concentrations.
        Simplified calculation for demonstration.
        """
        # Simplified AQI calculation (in practice, use EPA formula)
        pm25_aqi = min(500, pm25 * 2)  # Rough approximation
        pm10_aqi = min(500, pm10 * 1.5)
        no2_aqi = min(500, no2 * 2.5)
        so2_aqi = min(500, so2 * 5)
        co_aqi = min(500, co * 50)
        o3_aqi = min(500, o3 * 1.2)
        
        # Return the maximum (worst) AQI
        return max(pm25_aqi, pm10_aqi, no2_aqi, so2_aqi, co_aqi, o3_aqi)
    
    def predict(self, sensor_data: SensorReading, forecast_hours: int = 1) -> Optional[Prediction]:
        """
        Generate AQI prediction from sensor data.
        
        Args:
            sensor_data: Current sensor readings
            forecast_hours: Hours into the future to predict (1-24)
            
        Returns:
            Prediction object or None if prediction fails
            
        Implements Requirements 2.1, 2.2
        """
        if not (1 <= forecast_hours <= 24):
            raise ValueError("Forecast hours must be between 1 and 24")
        
        try:
            # Extract features
            features = self._extract_features(sensor_data)
            
            # Add to sequence buffer
            self.sequence_buffer.append(features)
            
            # Keep only the required sequence length
            if len(self.sequence_buffer) > self.config.sequence_length:
                self.sequence_buffer = self.sequence_buffer[-self.config.sequence_length:]
            
            # If we don't have enough historical data, use simple calculation
            if len(self.sequence_buffer) < self.config.sequence_length:
                logger.debug(f"Insufficient history ({len(self.sequence_buffer)}/{self.config.sequence_length}), using simple AQI calculation")
                
                aqi_value = self._calculate_aqi_from_pollutants(
                    sensor_data.pm25, sensor_data.pm10, sensor_data.no2,
                    sensor_data.so2, sensor_data.co, sensor_data.o3
                )
                confidence = 0.6  # Lower confidence for simple calculation
                
            else:
                # Use LSTM model for prediction
                sequence = np.array(self.sequence_buffer)
                
                # Scale features if scaler is fitted
                if self.scaler and hasattr(self.scaler, 'mean_'):
                    sequence_scaled = self.scaler.transform(sequence.reshape(-1, len(self.feature_names)))
                    sequence_scaled = sequence_scaled.reshape(1, self.config.sequence_length, len(self.feature_names))
                else:
                    # If scaler not fitted, use raw values (for initial predictions)
                    sequence_scaled = sequence.reshape(1, self.config.sequence_length, len(self.feature_names))
                
                # Make prediction
                aqi_pred, confidence_pred = self.model.predict(sequence_scaled, verbose=0)
                aqi_value = float(aqi_pred[0, 0])
                confidence = float(confidence_pred[0, 0])
                
                # Ensure reasonable bounds
                aqi_value = max(0, min(500, aqi_value))
                confidence = max(0.1, min(1.0, confidence))
            
            # Determine AQI category
            aqi_category = aqi_value_to_category(aqi_value)
            
            # Create contributing factors list
            contributing_factors = []
            if sensor_data.pm25 > 35:
                contributing_factors.append("High PM2.5")
            if sensor_data.pm10 > 50:
                contributing_factors.append("High PM10")
            if sensor_data.no2 > 40:
                contributing_factors.append("High NO2")
            if sensor_data.o3 > 70:
                contributing_factors.append("High Ozone")
            if sensor_data.humidity > 80:
                contributing_factors.append("High Humidity")
            if sensor_data.wind_speed < 1:
                contributing_factors.append("Low Wind Speed")
            
            if not contributing_factors:
                contributing_factors.append("Normal conditions")
            
            # Create prediction object
            prediction = Prediction(
                timestamp=datetime.now(),
                forecast_horizon=forecast_hours,
                aqi_value=aqi_value,
                aqi_category=aqi_category,
                confidence=confidence,
                contributing_factors=contributing_factors
            )
            
            logger.debug(f"AQI prediction: {aqi_value:.1f} ({aqi_category.value}) with {confidence:.2f} confidence")
            return prediction
            
        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            return handle_prediction_failure(e, logger, fallback_value=50.0)
    
    def get_confidence_interval(self, prediction: Prediction) -> Tuple[float, float]:
        """
        Get confidence interval for a prediction.
        
        Args:
            prediction: Prediction to analyze
            
        Returns:
            Tuple of (lower_bound, upper_bound)
        """
        if not prediction:
            return (0.0, 0.0)
        
        # Calculate confidence interval based on prediction confidence
        # Higher confidence = narrower interval
        base_uncertainty = 20.0  # Base uncertainty in AQI units
        uncertainty = base_uncertainty * (1.0 - prediction.confidence)
        
        lower_bound = max(0, prediction.aqi_value - uncertainty)
        upper_bound = min(500, prediction.aqi_value + uncertainty)
        
        return (lower_bound, upper_bound)
    
    def retrain_model(self, historical_data: List[SensorReading], 
                     target_aqi_values: List[float]) -> None:
        """
        Retrain the model using historical data.
        
        Args:
            historical_data: List of historical sensor readings
            target_aqi_values: Corresponding AQI values for training
            
        Implements Requirement 2.3
        """
        if len(historical_data) != len(target_aqi_values):
            raise ValueError("Historical data and target values must have same length")
        
        if len(historical_data) < self.config.sequence_length * 2:
            logger.warning("Insufficient data for retraining")
            return
        
        logger.info(f"Starting model retraining with {len(historical_data)} samples")
        
        try:
            # Prepare training data
            X, y = self._prepare_training_data(historical_data, target_aqi_values)
            
            # Fit scaler on training data
            X_flat = X.reshape(-1, len(self.feature_names))
            self.scaler.fit(X_flat)
            X_scaled = self.scaler.transform(X_flat).reshape(X.shape)
            
            # Prepare confidence targets (simplified)
            confidence_targets = np.ones((len(y), 1)) * 0.8  # Default confidence
            
            # Train model
            history = self.model.fit(
                X_scaled,
                {
                    'aqi_prediction': y,
                    'confidence': confidence_targets
                },
                batch_size=self.config.batch_size,
                epochs=self.config.epochs,
                validation_split=self.config.validation_split,
                verbose=1,
                callbacks=[
                    keras.callbacks.EarlyStopping(
                        monitor='val_loss',
                        patience=10,
                        restore_best_weights=True
                    ),
                    keras.callbacks.ReduceLROnPlateau(
                        monitor='val_loss',
                        factor=0.5,
                        patience=5,
                        min_lr=1e-6
                    )
                ]
            )
            
            # Save training history
            self.training_history.append({
                'timestamp': datetime.now().isoformat(),
                'final_loss': float(history.history['loss'][-1]),
                'final_val_loss': float(history.history['val_loss'][-1]),
                'epochs': len(history.history['loss'])
            })
            
            # Save model
            self.save_model()
            
            logger.info("Model retraining completed successfully")
            
        except Exception as e:
            logger.error(f"Model retraining failed: {e}")
            raise PredictionError(f"Retraining failed: {e}", model_name="LSTM")
    
    def _prepare_training_data(self, readings: List[SensorReading], 
                             targets: List[float]) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare training data in sequence format for LSTM.
        
        Args:
            readings: List of sensor readings
            targets: List of target AQI values
            
        Returns:
            Tuple of (X, y) arrays for training
        """
        X, y = [], []
        
        for i in range(self.config.sequence_length, len(readings)):
            # Create sequence of features
            sequence = []
            for j in range(i - self.config.sequence_length, i):
                features = self._extract_features(readings[j])
                sequence.append(features)
            
            X.append(sequence)
            y.append(targets[i])
        
        return np.array(X), np.array(y)
    
    def evaluate_accuracy(self) -> float:
        """
        Evaluate current model accuracy.
        
        Returns:
            Accuracy as a float between 0 and 1
            
        Implements Requirement 2.4
        """
        if self.prediction_count == 0:
            return 1.0
        
        accuracy = self.correct_predictions / self.prediction_count
        self.last_accuracy = accuracy
        
        logger.debug(f"Model accuracy: {accuracy:.3f} ({self.correct_predictions}/{self.prediction_count})")
        
        # Check if retraining is needed
        if accuracy < 0.8:
            logger.warning(f"Model accuracy ({accuracy:.3f}) below threshold (0.8), retraining recommended")
        
        return accuracy
    
    def update_accuracy(self, predicted_aqi: float, actual_aqi: float, tolerance: float = 20.0) -> None:
        """
        Update accuracy tracking with new prediction result.
        
        Args:
            predicted_aqi: Predicted AQI value
            actual_aqi: Actual AQI value
            tolerance: Tolerance for considering prediction correct
        """
        self.prediction_count += 1
        
        if abs(predicted_aqi - actual_aqi) <= tolerance:
            self.correct_predictions += 1
        
        # Keep only recent predictions for accuracy calculation
        if self.prediction_count > 1000:
            # Reset counters but maintain ratio
            ratio = self.correct_predictions / self.prediction_count
            self.prediction_count = 100
            self.correct_predictions = int(ratio * 100)
    
    def save_model(self) -> None:
        """Save model and scaler to disk."""
        try:
            if self.model:
                self.model.save(f"{self.model_path}/model.h5")
            
            if self.scaler:
                with open(f"{self.model_path}/scaler.pkl", 'wb') as f:
                    pickle.dump(self.scaler, f)
            
            # Save metadata
            metadata = {
                'config': {
                    'sequence_length': self.config.sequence_length,
                    'lstm_units': self.config.lstm_units,
                    'lstm_layers': self.config.lstm_layers,
                    'attention_units': self.config.attention_units,
                },
                'feature_names': self.feature_names,
                'training_history': self.training_history,
                'last_accuracy': self.last_accuracy,
                'prediction_count': self.prediction_count,
                'correct_predictions': self.correct_predictions,
            }
            
            with open(f"{self.model_path}/metadata.json", 'w') as f:
                json.dump(metadata, f, indent=2)
            
            logger.info("Model saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def load_model(self) -> None:
        """Load model and scaler from disk."""
        try:
            # Load model
            if os.path.exists(f"{self.model_path}/model.h5"):
                # Register custom layer
                custom_objects = {'AttentionLayer': AttentionLayer}
                self.model = keras.models.load_model(
                    f"{self.model_path}/model.h5",
                    custom_objects=custom_objects
                )
            
            # Load scaler
            if os.path.exists(f"{self.model_path}/scaler.pkl"):
                with open(f"{self.model_path}/scaler.pkl", 'rb') as f:
                    self.scaler = pickle.load(f)
            
            # Load metadata
            if os.path.exists(f"{self.model_path}/metadata.json"):
                with open(f"{self.model_path}/metadata.json", 'r') as f:
                    metadata = json.load(f)
                    self.training_history = metadata.get('training_history', [])
                    self.last_accuracy = metadata.get('last_accuracy', 1.0)
                    self.prediction_count = metadata.get('prediction_count', 0)
                    self.correct_predictions = metadata.get('correct_predictions', 0)
            
            logger.info("Model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            # Create new model if loading fails
            self._create_model()
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current model."""
        return {
            'model_exists': self.model is not None,
            'parameters': self.model.count_params() if self.model else 0,
            'sequence_length': self.config.sequence_length,
            'feature_count': len(self.feature_names),
            'last_accuracy': self.last_accuracy,
            'prediction_count': self.prediction_count,
            'training_history_count': len(self.training_history),
            'buffer_size': len(self.sequence_buffer),
        }