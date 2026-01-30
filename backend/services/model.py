"""
ML Model Service
XGBoost model training, evaluation, and prediction
"""

import json
import logging
import os
import pickle
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Model artifacts directory
ARTIFACTS_DIR = "models/artifacts"


def ensure_artifacts_dir():
    """Ensure the artifacts directory exists."""
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)


# =============================================================================
# MODEL TRAINER
# =============================================================================


class ModelTrainer:
    """
    Train XGBoost model for Nifty prediction.
    """
    
    def __init__(self, db: Session):
        self.db = db
        ensure_artifacts_dir()
    
    def load_training_data(self) -> pd.DataFrame:
        """
        Load training data from CSV or generate it.
        """
        csv_path = "training_data.csv"
        
        if os.path.exists(csv_path):
            logger.info(f"Loading training data from {csv_path}")
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            return df
        else:
            # Generate training data
            logger.info("Generating training data...")
            from services.processor import FeatureGenerator
            
            generator = FeatureGenerator(self.db)
            result = generator.generate_training_data()
            
            if result["status"] != "success":
                raise ValueError(result.get("message", "Failed to generate training data"))
            
            return result["data"]
    
    def train(
        self,
        test_size: float = 0.2,
        random_state: int = 42,
    ) -> Dict[str, Any]:
        """
        Train the XGBoost model.
        
        Args:
            test_size: Fraction of data for testing
            random_state: Random seed for reproducibility
        
        Returns:
            Dictionary with training results and metrics
        """
        try:
            from sklearn.metrics import (accuracy_score, classification_report,
                                         confusion_matrix, f1_score,
                                         precision_score, recall_score)
            from sklearn.model_selection import train_test_split
            from xgboost import XGBClassifier
        except ImportError as e:
            logger.error(f"Missing ML dependencies: {e}")
            raise ImportError(
                "ML dependencies not installed. Run: pip install xgboost scikit-learn"
            )
        
        logger.info("Starting model training...")
        
        # Load data
        df = self.load_training_data()
        logger.info(f"Loaded {len(df)} samples")
        
        if len(df) < 100:
            raise ValueError(f"Not enough training data. Have {len(df)}, need at least 100.")
        
        # Separate features and target
        target_cols = ["target", "next_day_return"]
        feature_cols = [c for c in df.columns if c not in target_cols]
        
        X = df[feature_cols]
        y = df["target"]
        
        # Handle any remaining NaN values
        X = X.fillna(0)
        
        logger.info(f"Features: {len(feature_cols)}, Samples: {len(X)}")
        
        # Split data - use time-based split for financial data
        # Last portion for testing (more realistic than random split)
        split_idx = int(len(X) * (1 - test_size))
        
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
        
        logger.info(f"Train: {len(X_train)}, Test: {len(X_test)}")
        
        # Train XGBoost model
        model = XGBClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="multi:softmax",
            num_class=3,  # -1, 0, 1 mapped to 0, 1, 2
            random_state=random_state,
            use_label_encoder=False,
            eval_metric="mlogloss",
        )
        
        # Map labels to 0, 1, 2 for XGBoost
        label_map = {-1: 0, 0: 1, 1: 2}
        label_map_reverse = {0: -1, 1: 0, 2: 1}
        
        y_train_mapped = y_train.map(label_map)
        y_test_mapped = y_test.map(label_map)
        
        logger.info("Training XGBoost model...")
        model.fit(
            X_train, 
            y_train_mapped,
            eval_set=[(X_test, y_test_mapped)],
            verbose=False,
        )
        
        # Predictions
        y_pred_mapped = model.predict(X_test)
        y_pred = pd.Series(y_pred_mapped).map(label_map_reverse)
        
        # Calculate metrics (convert to Python float for JSON serialization)
        accuracy = float(accuracy_score(y_test, y_pred))
        
        # Per-class metrics
        precision = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
        recall = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
        f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
        
        # Confusion matrix
        cm = confusion_matrix(y_test, y_pred, labels=[-1, 0, 1])
        
        logger.info(f"Accuracy: {accuracy:.4f}")
        logger.info(f"F1 Score: {f1:.4f}")
        
        # Feature importance (convert numpy float32 to Python float for JSON serialization)
        feature_importance = {
            col: float(imp) for col, imp in zip(feature_cols, model.feature_importances_)
        }
        
        # Sort by importance
        sorted_importance = sorted(
            feature_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        top_10_features = sorted_importance[:10]
        logger.info("Top 10 features:")
        for feat, imp in top_10_features:
            logger.info(f"  {feat}: {imp:.4f}")
        
        # Save model
        model_path = os.path.join(ARTIFACTS_DIR, "xgboost_model.pkl")
        with open(model_path, "wb") as f:
            pickle.dump(model, f)
        logger.info(f"Model saved to {model_path}")
        
        # Save feature columns (needed for prediction)
        features_path = os.path.join(ARTIFACTS_DIR, "feature_columns.json")
        with open(features_path, "w") as f:
            json.dump(feature_cols, f)
        
        # Save feature importance
        importance_path = os.path.join(ARTIFACTS_DIR, "feature_importance.json")
        with open(importance_path, "w") as f:
            json.dump(feature_importance, f)
        
        # Save model info (ensure all values are JSON serializable)
        train_label_dist = {int(k): int(v) for k, v in y_train.value_counts().to_dict().items()}
        test_label_dist = {int(k): int(v) for k, v in y_test.value_counts().to_dict().items()}
        
        model_info = {
            "version": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "trained_at": datetime.now().isoformat(),
            "samples": int(len(df)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "features": int(len(feature_cols)),
            "accuracy": round(accuracy, 4),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "label_distribution": {
                "train": train_label_dist,
                "test": test_label_dist,
            },
        }
        
        info_path = os.path.join(ARTIFACTS_DIR, "model_info.json")
        with open(info_path, "w") as f:
            json.dump(model_info, f, indent=2, default=str)
        
        # Return results (ensure all values are JSON serializable)
        return {
            "status": "success",
            "model_version": model_info["version"],
            "metrics": {
                "accuracy": round(accuracy, 4),
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1_score": round(f1, 4),
            },
            "data_info": {
                "total_samples": int(len(df)),
                "train_samples": int(len(X_train)),
                "test_samples": int(len(X_test)),
                "features": int(len(feature_cols)),
            },
            "confusion_matrix": {
                "labels": ["BEARISH", "NEUTRAL", "BULLISH"],
                "matrix": [[int(cell) for cell in row] for row in cm.tolist()],
            },
            "top_features": [
                {"feature": f, "importance": round(float(i), 4)}
                for f, i in top_10_features
            ],
            "model_path": model_path,
        }


# =============================================================================
# MODEL PREDICTOR
# =============================================================================


class ModelPredictor:
    """
    Make predictions using trained XGBoost model.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.model = None
        self.feature_cols = None
        self._load_model()
    
    def _load_model(self):
        """Load the trained model and feature columns."""
        model_path = os.path.join(ARTIFACTS_DIR, "xgboost_model.pkl")
        features_path = os.path.join(ARTIFACTS_DIR, "feature_columns.json")
        
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model not found at {model_path}")
        
        with open(model_path, "rb") as f:
            self.model = pickle.load(f)
        
        with open(features_path, "r") as f:
            self.feature_cols = json.load(f)
        
        logger.info("Model loaded successfully")
    
    def predict_today(self) -> Dict[str, Any]:
        """
        Generate prediction for today.
        
        Returns:
            Dictionary with prediction, confidence, and details
        """
        from services.processor import FeatureGenerator

        # Generate features for today
        generator = FeatureGenerator(self.db)
        result = generator.generate_features_for_date()
        
        features = result["features"]
        
        # Create DataFrame with feature columns in correct order
        X = pd.DataFrame([features])
        
        # Ensure all required columns exist
        for col in self.feature_cols:
            if col not in X.columns:
                X[col] = 0
        
        # Select only the feature columns in correct order
        X = X[self.feature_cols]
        
        # Handle NaN
        X = X.fillna(0)
        
        # Get prediction
        pred_mapped = self.model.predict(X)[0]
        
        # Map back to original labels
        label_map_reverse = {0: -1, 1: 0, 2: 1}
        prediction = label_map_reverse[pred_mapped]
        
        # Get probabilities
        probas = self.model.predict_proba(X)[0]
        
        # Map probabilities to labels
        prob_bearish = float(probas[0])
        prob_neutral = float(probas[1])
        prob_bullish = float(probas[2])
        
        # Determine trend label
        if prediction == 1:
            trend = "BULLISH"
            probability = prob_bullish * 100
        elif prediction == -1:
            trend = "BEARISH"
            probability = prob_bearish * 100
        else:
            trend = "NEUTRAL"
            probability = prob_neutral * 100
        
        # Get model info
        info_path = os.path.join(ARTIFACTS_DIR, "model_info.json")
        with open(info_path, "r") as f:
            model_info = json.load(f)
        
        return {
            "status": "success",
            "prediction_date": result["date"],
            "generated_at": datetime.now().isoformat(),
            "trend": trend,
            "probability": round(probability, 2),
            "probabilities": {
                "BULLISH": round(prob_bullish * 100, 2),
                "NEUTRAL": round(prob_neutral * 100, 2),
                "BEARISH": round(prob_bearish * 100, 2),
            },
            "node_scores": result["node_scores"],
            "total_weighted_score": result["total_score"],
            "model_version": model_info.get("version"),
            "model_accuracy": model_info.get("accuracy"),
            "disclaimer": (
                "This prediction is for educational purposes only. "
                "Do not make investment decisions based solely on this prediction."
            ),
        }
    
    def predict_from_features(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Make prediction from pre-calculated features.
        
        Useful for the What-If simulator.
        
        Args:
            features: Dictionary of feature name -> value
        
        Returns:
            Prediction result
        """
        # Create DataFrame
        X = pd.DataFrame([features])
        
        # Ensure all required columns exist
        for col in self.feature_cols:
            if col not in X.columns:
                X[col] = 0
        
        # Select only the feature columns in correct order
        X = X[self.feature_cols]
        X = X.fillna(0)
        
        # Get prediction
        pred_mapped = self.model.predict(X)[0]
        
        # Map back to original labels
        label_map_reverse = {0: -1, 1: 0, 2: 1}
        prediction = label_map_reverse[pred_mapped]
        
        # Get probabilities
        probas = self.model.predict_proba(X)[0]
        
        return {
            "prediction": prediction,
            "trend": {1: "BULLISH", 0: "NEUTRAL", -1: "BEARISH"}[prediction],
            "probabilities": {
                "BULLISH": round(probas[2] * 100, 2),
                "NEUTRAL": round(probas[1] * 100, 2),
                "BEARISH": round(probas[0] * 100, 2),
            },
        }