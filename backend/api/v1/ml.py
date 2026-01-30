"""
Machine Learning API Endpoints
Training, prediction, and model management
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.dependencies import get_db
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from services.processor import FeatureGenerator
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


# =============================================================================
# TRAINING DATA ENDPOINTS
# =============================================================================


@router.post(
    "/prepare-training-data",
    summary="Generate training dataset from historical data",
    response_description="Training data statistics and summary",
)
def prepare_training_data(
    threshold_pct: float = Query(
        0.25,
        ge=0.0,
        le=2.0,
        description="Return threshold for BULLISH/BEARISH classification (default 0.25%)",
    ),
    export_csv: bool = Query(
        True,
        description="Export training data to CSV file",
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Generate complete training dataset from all historical market data.
    
    This endpoint:
    1. Fetches all historical data for all tracked indices
    2. Calculates 300+ features (technical indicators, lags, calendar) for each day
    3. Creates target labels (BULLISH/BEARISH/NEUTRAL) from Nifty's next-day return
    4. Optionally exports to CSV for external ML training
    
    *Label Logic:*
    - BULLISH (1): Next-day Nifty return > threshold%
    - BEARISH (-1): Next-day Nifty return < -threshold%
    - NEUTRAL (0): Otherwise
    
    *Requirements:*
    - Run ⁠ /market/collect?days=1825 ⁠ first to collect 5 years of data
    - Minimum 60 days of data required for feature calculation
    """
    generator = FeatureGenerator(db)
    
    try:
        result = generator.generate_training_data(
            min_history_days=60,
            threshold_pct=threshold_pct,
        )
        
        if result["status"] != "success":
            raise HTTPException(status_code=400, detail=result.get("message", "Failed"))
        
        # Export to CSV if requested
        csv_path = None
        if export_csv:
            csv_path = generator.export_training_csv("training_data.csv")
        
        # Remove DataFrame from response (too large for JSON)
        response = {k: v for k, v in result.items() if k != "data"}
        response["csv_exported"] = csv_path is not None
        response["csv_path"] = csv_path
        
        return response
        
    except Exception as e:
        logger.error(f"Error preparing training data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/download-training-data",
    summary="Download training data as CSV",
    response_description="CSV file download",
)
def download_training_data():
    """
    Download the generated training data CSV file.
    
    *Note:* Run ⁠ /ml/prepare-training-data ⁠ first to generate the file.
    """
    csv_path = "training_data.csv"
    
    if not os.path.exists(csv_path):
        raise HTTPException(
            status_code=404,
            detail="Training data not found. Run /ml/prepare-training-data first.",
        )
    
    return FileResponse(
        path=csv_path,
        filename="artha_training_data.csv",
        media_type="text/csv",
    )


@router.get(
    "/training-data-info",
    summary="Get info about the training data",
    response_description="Training data statistics",
)
def get_training_data_info(
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get information about available training data without generating it.
    
    Returns counts of market data records and date ranges.
    """
    from db.models import IndexConfig, MarketDataDaily
    from sqlalchemy import func

    # Count total records
    total_records = db.query(func.count(MarketDataDaily.id)).scalar()
    
    # Get date range
    min_date = db.query(func.min(MarketDataDaily.date)).scalar()
    max_date = db.query(func.max(MarketDataDaily.date)).scalar()
    
    # Count unique dates
    unique_dates = db.query(func.count(func.distinct(MarketDataDaily.date))).scalar()
    
    # Count by node
    node_counts = db.query(
        MarketDataDaily.node,
        func.count(MarketDataDaily.id)
    ).group_by(MarketDataDaily.node).all()
    
    # Get Nifty record count
    nifty_count = db.query(func.count(MarketDataDaily.id)).filter(
        MarketDataDaily.symbol == "^NSEI"
    ).scalar()
    
    return {
        "total_records": total_records,
        "unique_dates": unique_dates,
        "nifty_records": nifty_count,
        "date_range": {
            "start": min_date.isoformat() if min_date else None,
            "end": max_date.isoformat() if max_date else None,
        },
        "records_by_node": {node: count for node, count in node_counts if node},
        "ready_for_training": unique_dates >= 60,
        "recommended_min_days": 250,
        "message": (
            f"You have {unique_dates} trading days. "
            f"{'Ready for training!' if unique_dates >= 250 else f'Recommend collecting at least {250 - unique_dates} more days.'}"
        ),
    }


# =============================================================================
# MODEL TRAINING ENDPOINTS
# =============================================================================


@router.post(
    "/train",
    summary="Train the XGBoost prediction model",
    response_description="Training results and model metrics",
)
def train_model(
    test_size: float = Query(
        0.2,
        ge=0.1,
        le=0.4,
        description="Fraction of data for testing (0.1-0.4)",
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Train an XGBoost model on the historical data.
    
    This endpoint:
    1. Loads the training data
    2. Splits into train/test sets
    3. Trains an XGBoost classifier
    4. Evaluates on test set
    5. Saves the model to disk
    
    *Requirements:*
    - Run ⁠ /ml/prepare-training-data ⁠ first
    - At least 200 samples recommended
    """
    from services.model import ModelTrainer
    
    try:
        trainer = ModelTrainer(db)
        result = trainer.train(test_size=test_size)
        return result
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Model training service not yet implemented. Check /services/model.py",
        )
    except Exception as e:
        logger.error(f"Training failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/predict",
    summary="Generate prediction for today",
    response_description="Nifty prediction with confidence",
)
def predict_today(
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Generate a prediction for today's Nifty movement.
    
    This endpoint:
    1. Generates current features from latest market data
    2. Loads the trained model
    3. Makes a prediction with confidence interval
    
    *Requirements:*
    - Train a model first with ⁠ /ml/train ⁠
    - Have recent market data collected
    """
    from services.model import ModelPredictor
    
    try:
        predictor = ModelPredictor(db)
        result = predictor.predict_today()
        return result
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Prediction service not yet implemented. Check /services/model.py",
        )
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="No trained model found. Run /ml/train first.",
        )
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/model-info",
    summary="Get information about the trained model",
    response_description="Model metadata and performance metrics",
)
def get_model_info() -> Dict[str, Any]:
    """
    Get information about the currently trained model.
    
    Returns model version, accuracy metrics, feature importance, etc.
    """
    model_path = "models/artifacts/model_info.json"
    
    if not os.path.exists(model_path):
        raise HTTPException(
            status_code=404,
            detail="No model info found. Train a model first with /ml/train",
        )
    
    with open(model_path, "r") as f:
        info = json.load(f)
    
    return info


@router.get(
    "/feature-importance",
    summary="Get feature importance from trained model",
    response_description="Top features and their importance scores",
)
def get_feature_importance(
    top_n: int = Query(20, ge=5, le=100, description="Number of top features to return"),
) -> Dict[str, Any]:
    """
    Get the most important features from the trained model.
    
    Shows which global market indicators have the strongest
    predictive power for Nifty movement.
    """
    importance_path = "models/artifacts/feature_importance.json"
    
    if not os.path.exists(importance_path):
        raise HTTPException(
            status_code=404,
            detail="No feature importance found. Train a model first with /ml/train",
        )
    
    with open(importance_path, "r") as f:
        all_importance = json.load(f)
    
    # Sort by importance and take top N
    sorted_features = sorted(
        all_importance.items(),
        key=lambda x: x[1],
        reverse=True
    )[:top_n]
    
    return {
        "top_features": [{"feature": f, "importance": i} for f, i in sorted_features],
        "total_features": len(all_importance),
    }