"""
Edge Deployment Optimization Module.

This module provides model optimization techniques for edge deployment including
quantization, pruning, and TensorFlow Lite conversion to meet edge constraints.
"""

import os
import numpy as np
from typing import Optional, Dict, Any, Tuple
import time

try:
    import tensorflow as tf
    from tensorflow import keras
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False
    tf = None
    keras = None

from .utils import get_logger
from .models import SensorReading

logger = get_logger(__name__)


class EdgeOptimizer:
    """
    Handles model optimization for edge deployment.
    
    Implements Requirements:
    - 3.2: Inference time under 100ms
    - 3.4: Model size under 50MB
    - 3.5: Memory management and compression
    """
    
    def __init__(self):
        """Initialize the edge optimizer."""
        if not TF_AVAILABLE:
            raise ImportError("TensorFlow is required for edge optimization")
        
        self.optimized_models: Dict[str, Any] = {}
        logger.info("EdgeOptimizer initialized")
    
    def quantize_model(self, model: keras.Model, 
                      representative_dataset: Optional[np.ndarray] = None) -> tf.lite.TFLiteConverter:
        """
        Apply INT8 quantization to reduce model size and improve inference speed.
        
        Args:
            model: Keras model to quantize
            representative_dataset: Representative dataset for calibration
            
        Returns:
            TensorFlow Lite converter with quantization applied
            
        Implements Requirement 3.2, 3.4
        """
        logger.info("Starting model quantization to INT8 precision")
        
        # Convert to TensorFlow Lite
        converter = tf.lite.TFLiteConverter.from_keras_model(model)
        
        # Enable optimizations
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        
        # Set quantization to INT8
        converter.target_spec.supported_types = [tf.int8]
        
        # If representative dataset provided, use for calibration
        if representative_dataset is not None:
            def representative_data_gen():
                for i in range(min(100, len(representative_dataset))):
                    yield [representative_dataset[i:i+1].astype(np.float32)]
            
            converter.representative_dataset = representative_data_gen
            converter.inference_input_type = tf.int8
            converter.inference_output_type = tf.int8
        
        logger.info("Model quantization configuration completed")
        return converter
    
    def prune_model(self, model: keras.Model, target_sparsity: float = 0.3) -> keras.Model:
        """
        Apply magnitude-based pruning to reduce model size.
        
        Args:
            model: Keras model to prune
            target_sparsity: Target sparsity level (0.0 to 0.9)
            
        Returns:
            Pruned model
            
        Implements Requirement 3.4
        """
        try:
            import tensorflow_model_optimization as tfmot
        except ImportError:
            logger.warning("tensorflow_model_optimization not available, skipping pruning")
            return model
        
        logger.info(f"Starting model pruning with target sparsity: {target_sparsity}")
        
        # Define pruning parameters
        pruning_params = {
            'pruning_schedule': tfmot.sparsity.keras.PolynomialDecay(
                initial_sparsity=0.0,
                final_sparsity=target_sparsity,
                begin_step=0,
                end_step=1000
            )
        }
        
        # Apply pruning to dense layers only
        def apply_pruning_to_dense(layer):
            if isinstance(layer, keras.layers.Dense):
                return tfmot.sparsity.keras.prune_low_magnitude(layer, **pruning_params)
            return layer
        
        # Clone model with pruning
        pruned_model = keras.models.clone_model(
            model,
            clone_function=apply_pruning_to_dense,
        )
        
        # Copy weights
        pruned_model.set_weights(model.get_weights())
        
        # Compile pruned model
        pruned_model.compile(
            optimizer=model.optimizer,
            loss=model.loss,
            metrics=model.metrics
        )
        
        logger.info("Model pruning completed")
        return pruned_model
    
    def create_tflite_model(self, model: keras.Model, 
                           representative_dataset: Optional[np.ndarray] = None,
                           output_path: str = "models/optimized_model.tflite") -> str:
        """
        Create optimized TensorFlow Lite model for edge deployment.
        
        Args:
            model: Keras model to optimize
            representative_dataset: Dataset for quantization calibration
            output_path: Path to save the TFLite model
            
        Returns:
            Path to the saved TFLite model
            
        Implements Requirements 3.2, 3.4
        """
        logger.info("Creating TensorFlow Lite model for edge deployment")
        
        # Apply quantization
        converter = self.quantize_model(model, representative_dataset)
        
        try:
            # Convert model
            tflite_model = converter.convert()
            
            # Create output directory
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # Save TFLite model
            with open(output_path, 'wb') as f:
                f.write(tflite_model)
            
            # Get model size
            model_size_mb = len(tflite_model) / (1024 * 1024)
            
            logger.info(f"TFLite model created: {output_path}")
            logger.info(f"Model size: {model_size_mb:.2f} MB")
            
            if model_size_mb > 50:
                logger.warning(f"Model size ({model_size_mb:.2f} MB) exceeds 50MB target")
            else:
                logger.info("Model size meets edge deployment requirements (<50MB)")
            
            return output_path
            
        except Exception as e:
            logger.error(f"TFLite conversion failed: {e}")
            raise
    
    def benchmark_inference_time(self, model_path: str, 
                                test_data: np.ndarray, 
                                num_runs: int = 100) -> Dict[str, float]:
        """
        Benchmark inference time for edge deployment validation.
        
        Args:
            model_path: Path to TFLite model
            test_data: Test data for benchmarking
            num_runs: Number of inference runs for averaging
            
        Returns:
            Dictionary with timing statistics
            
        Implements Requirement 3.2: <100ms inference time
        """
        logger.info(f"Benchmarking inference time with {num_runs} runs")
        
        # Load TFLite model
        interpreter = tf.lite.Interpreter(model_path=model_path)
        interpreter.allocate_tensors()
        
        # Get input and output details
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        
        # Prepare test data
        if len(test_data.shape) == 2:
            test_data = test_data.reshape(1, *test_data.shape)
        
        inference_times = []
        
        # Warm-up runs
        for _ in range(10):
            interpreter.set_tensor(input_details[0]['index'], test_data.astype(np.float32))
            interpreter.invoke()
        
        # Benchmark runs
        for i in range(num_runs):
            start_time = time.perf_counter()
            
            interpreter.set_tensor(input_details[0]['index'], test_data.astype(np.float32))
            interpreter.invoke()
            
            end_time = time.perf_counter()
            inference_times.append((end_time - start_time) * 1000)  # Convert to ms
        
        # Calculate statistics
        stats = {
            'mean_ms': np.mean(inference_times),
            'median_ms': np.median(inference_times),
            'min_ms': np.min(inference_times),
            'max_ms': np.max(inference_times),
            'std_ms': np.std(inference_times),
            'p95_ms': np.percentile(inference_times, 95),
            'p99_ms': np.percentile(inference_times, 99)
        }
        
        logger.info(f"Inference time statistics:")
        logger.info(f"  Mean: {stats['mean_ms']:.2f} ms")
        logger.info(f"  Median: {stats['median_ms']:.2f} ms")
        logger.info(f"  95th percentile: {stats['p95_ms']:.2f} ms")
        
        # Check if meets requirements
        if stats['p95_ms'] <= 100:
            logger.info("✓ Inference time meets edge deployment requirements (<100ms)")
        else:
            logger.warning(f"✗ Inference time ({stats['p95_ms']:.2f}ms) exceeds 100ms target")
        
        return stats
    
    def optimize_for_edge(self, model: keras.Model, 
                         representative_dataset: np.ndarray,
                         output_dir: str = "models/edge_optimized") -> Dict[str, Any]:
        """
        Complete edge optimization pipeline.
        
        Args:
            model: Keras model to optimize
            representative_dataset: Dataset for optimization
            output_dir: Directory to save optimized models
            
        Returns:
            Dictionary with optimization results
            
        Implements Requirements 3.2, 3.4, 3.5
        """
        logger.info("Starting complete edge optimization pipeline")
        
        os.makedirs(output_dir, exist_ok=True)
        results = {}
        
        # 1. Original model size
        original_size = self._get_model_size(model)
        results['original_size_mb'] = original_size
        logger.info(f"Original model size: {original_size:.2f} MB")
        
        # 2. Apply pruning
        try:
            pruned_model = self.prune_model(model, target_sparsity=0.3)
            pruned_size = self._get_model_size(pruned_model)
            results['pruned_size_mb'] = pruned_size
            logger.info(f"Pruned model size: {pruned_size:.2f} MB")
            
            # Save pruned model
            pruned_path = os.path.join(output_dir, "pruned_model.h5")
            pruned_model.save(pruned_path)
            results['pruned_model_path'] = pruned_path
            
        except Exception as e:
            logger.warning(f"Pruning failed: {e}, using original model")
            pruned_model = model
            results['pruned_size_mb'] = original_size
        
        # 3. Create TFLite model
        tflite_path = os.path.join(output_dir, "quantized_model.tflite")
        tflite_model_path = self.create_tflite_model(
            pruned_model, 
            representative_dataset, 
            tflite_path
        )
        results['tflite_model_path'] = tflite_model_path
        
        # Get TFLite model size
        tflite_size = os.path.getsize(tflite_model_path) / (1024 * 1024)
        results['tflite_size_mb'] = tflite_size
        
        # 4. Benchmark inference time
        test_sample = representative_dataset[:1] if len(representative_dataset) > 0 else None
        if test_sample is not None:
            timing_stats = self.benchmark_inference_time(tflite_model_path, test_sample)
            results['inference_stats'] = timing_stats
        
        # 5. Calculate compression ratio
        compression_ratio = original_size / tflite_size if tflite_size > 0 else 1.0
        results['compression_ratio'] = compression_ratio
        
        # 6. Summary
        logger.info("Edge optimization completed:")
        logger.info(f"  Original size: {original_size:.2f} MB")
        logger.info(f"  Optimized size: {tflite_size:.2f} MB")
        logger.info(f"  Compression ratio: {compression_ratio:.1f}x")
        logger.info(f"  Size target met: {'✓' if tflite_size <= 50 else '✗'}")
        
        if 'inference_stats' in results:
            inference_ok = results['inference_stats']['p95_ms'] <= 100
            logger.info(f"  Inference target met: {'✓' if inference_ok else '✗'}")
        
        return results
    
    def _get_model_size(self, model: keras.Model) -> float:
        """
        Get model size in MB.
        
        Args:
            model: Keras model
            
        Returns:
            Model size in MB
        """
        # Save model temporarily to get size
        temp_path = "/tmp/temp_model.h5"
        model.save(temp_path)
        size_mb = os.path.getsize(temp_path) / (1024 * 1024)
        
        # Clean up
        if os.path.exists(temp_path):
            os.remove(temp_path)
        
        return size_mb
    
    def load_tflite_model(self, model_path: str) -> tf.lite.Interpreter:
        """
        Load TensorFlow Lite model for inference.
        
        Args:
            model_path: Path to TFLite model
            
        Returns:
            TFLite interpreter
        """
        interpreter = tf.lite.Interpreter(model_path=model_path)
        interpreter.allocate_tensors()
        return interpreter
    
    def predict_with_tflite(self, interpreter: tf.lite.Interpreter, 
                           input_data: np.ndarray) -> np.ndarray:
        """
        Make prediction using TFLite model.
        
        Args:
            interpreter: TFLite interpreter
            input_data: Input data for prediction
            
        Returns:
            Prediction output
        """
        # Get input and output details
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        
        # Set input tensor
        interpreter.set_tensor(input_details[0]['index'], input_data.astype(np.float32))
        
        # Run inference
        interpreter.invoke()
        
        # Get output
        output_data = interpreter.get_tensor(output_details[0]['index'])
        return output_data


class EdgeAQIPredictor:
    """
    Optimized AQI predictor for edge deployment using TensorFlow Lite.
    """
    
    def __init__(self, tflite_model_path: str):
        """
        Initialize edge-optimized AQI predictor.
        
        Args:
            tflite_model_path: Path to TFLite model
        """
        self.model_path = tflite_model_path
        self.interpreter = None
        self.optimizer = EdgeOptimizer()
        
        # Load model
        self._load_model()
        
        logger.info(f"EdgeAQIPredictor initialized with model: {tflite_model_path}")
    
    def _load_model(self) -> None:
        """Load the TFLite model."""
        try:
            self.interpreter = self.optimizer.load_tflite_model(self.model_path)
            logger.info("TFLite model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load TFLite model: {e}")
            raise
    
    def predict_fast(self, sensor_data: SensorReading) -> Tuple[float, float]:
        """
        Fast prediction using optimized TFLite model.
        
        Args:
            sensor_data: Current sensor readings
            
        Returns:
            Tuple of (aqi_value, confidence)
        """
        if not self.interpreter:
            raise RuntimeError("Model not loaded")
        
        # Extract features
        features = np.array([
            sensor_data.pm25,
            sensor_data.pm10,
            sensor_data.no2,
            sensor_data.so2,
            sensor_data.co,
            sensor_data.o3,
            sensor_data.temperature,
            sensor_data.humidity,
            sensor_data.wind_speed
        ]).reshape(1, 1, 9)  # Reshape for sequence input
        
        # Make prediction
        start_time = time.perf_counter()
        output = self.optimizer.predict_with_tflite(self.interpreter, features)
        inference_time = (time.perf_counter() - start_time) * 1000
        
        # Extract AQI and confidence (assuming model outputs both)
        if len(output.shape) > 1 and output.shape[1] >= 2:
            aqi_value = float(output[0, 0])
            confidence = float(output[0, 1])
        else:
            aqi_value = float(output[0])
            confidence = 0.8  # Default confidence
        
        logger.debug(f"Edge prediction completed in {inference_time:.2f}ms")
        
        return aqi_value, confidence