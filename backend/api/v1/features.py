"""
Feature Engineering API Endpoints
Generate and view ML features from market data
"""

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.dependencies import get_db
from services.processor import FeatureGenerator, TechnicalIndicators
from services.collector import NODE_WEIGHTS

router = APIRouter(prefix="/features", tags=["Feature Engineering"])


# =============================================================================
# FEATURE GENERATION ENDPOINTS
# =============================================================================


@router.post(
    "/generate",
    summary="Generate ML features from market data",
    response_description="Generated features and node scores",
)
def generate_features(
    save: bool = Query(
        True,
        description="Save features to database",
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Generate all ML features for today's prediction.
    
    This endpoint:
    1. Calculates technical indicators (RSI, MACD, Bollinger) for all indices
    2. Generates lag features (1, 2, 3, 5-day returns)
    3. Computes weighted node scores (US, EU, Asia, etc.)
    4. Adds calendar features (day of week, expiry week, etc.)
    
    **Node Weights:**
    - US: 35% (S&P 500, Nasdaq, DXY)
    - Domestic: 20% (Nifty, Bank Nifty)
    - EU: 12% (DAX, FTSE)
    - Asia: 10% (Nikkei, KOSPI)
    - Commodity: 10% (Gold, Crude)
    - VIX: 8% (Fear index)
    - Geopolitics: 5% (Sentiment - placeholder)
    """
    generator = FeatureGenerator(db)
    
    try:
        result = generator.generate_features_for_date()
        
        if save:
            saved = generator.save_features(result)
            result["saved"] = saved
        
        return {
            "status": "success",
            **result,
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Feature generation failed: {str(e)}",
        )


@router.get(
    "/latest",
    summary="Get latest generated features",
    response_description="Most recent feature set",
)
def get_latest_features(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get the most recently generated features from the database.
    """
    from db.models import FeatureStore
    import json
    
    latest = db.query(FeatureStore).order_by(
        FeatureStore.date.desc()
    ).first()
    
    if not latest:
        raise HTTPException(
            status_code=404,
            detail="No features found. Run POST /features/generate first.",
        )
    
    return {
        "date": latest.date.isoformat(),
        "features": json.loads(latest.features_json),
        "node_scores": json.loads(latest.node_scores_json) if latest.node_scores_json else {},
    }


@router.get(
    "/symbol/{symbol}",
    summary="Get technical indicators for a symbol",
    response_description="Technical indicators and features",
)
def get_symbol_features(
    symbol: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Calculate and return technical indicators for a specific symbol.
    
    **Example symbols:**
    - `^GSPC` - S&P 500
    - `^NSEI` - Nifty 50
    - `GC=F` - Gold Futures
    """
    generator = FeatureGenerator(db)
    
    # Get symbol data
    df = generator.get_symbol_data(symbol, days=60)
    
    if df is None or df.empty:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for {symbol}. Run /market/collect first.",
        )
    
    # Get prefix
    prefix = generator._get_prefix(symbol)
    
    # Calculate features
    tech_features = generator.calculate_technical_features(df, prefix)
    lag_features = generator.calculate_lag_features(df, prefix)
    
    # Get latest price info
    latest = df.iloc[-1]
    
    return {
        "symbol": symbol,
        "latest_date": str(df.index[-1].date()),
        "latest_close": latest["close"],
        "technical_indicators": tech_features,
        "lag_features": lag_features,
        "data_points": len(df),
    }


# =============================================================================
# NODE SCORES ENDPOINTS
# =============================================================================


@router.get(
    "/node-scores",
    summary="Get current node scores",
    response_description="Weighted scores for each market node",
)
def get_node_scores(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Calculate and return current node scores.
    
    Each node (US, EU, Asia, etc.) gets a weighted score based on
    its constituent indices' performance and technical signals.
    
    **Score Interpretation:**
    - Positive score = Bullish signal
    - Negative score = Bearish signal
    - Score magnitude = Signal strength
    """
    generator = FeatureGenerator(db)
    
    try:
        result = generator.generate_features_for_date()
        
        node_scores = result.get("node_scores", {})
        total_score = result.get("total_score", 0)
        
        # Determine overall signal
        if total_score > 0.5:
            signal = "BULLISH"
            confidence = min(abs(total_score) * 10, 100)
        elif total_score < -0.5:
            signal = "BEARISH"
            confidence = min(abs(total_score) * 10, 100)
        else:
            signal = "NEUTRAL"
            confidence = 50
        
        return {
            "date": result["date"],
            "node_scores": node_scores,
            "node_weights": NODE_WEIGHTS,
            "total_weighted_score": total_score,
            "signal": signal,
            "confidence": round(confidence, 1),
            "interpretation": {
                "us": "bullish" if node_scores.get("us", 0) > 0 else "bearish",
                "domestic": "bullish" if node_scores.get("domestic", 0) > 0 else "bearish",
                "eu": "bullish" if node_scores.get("eu", 0) > 0 else "bearish",
                "asia": "bullish" if node_scores.get("asia", 0) > 0 else "bearish",
                "commodity": "bullish" if node_scores.get("commodity", 0) > 0 else "bearish",
                "vix": "low_fear" if node_scores.get("vix", 0) < 0 else "high_fear",
            },
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate node scores: {str(e)}",
        )


# =============================================================================
# UTILITY ENDPOINTS
# =============================================================================


@router.get(
    "/weights",
    summary="Get feature weights configuration",
    response_description="Node weights used in prediction",
)
def get_feature_weights() -> Dict[str, Any]:
    """
    Get the weight configuration for each node in the prediction model.
    
    These weights determine how much each global market
    contributes to the final Nifty 50 prediction.
    """
    return {
        "description": "Node weights for Nifty 50 prediction model",
        "weights": NODE_WEIGHTS,
        "total": sum(NODE_WEIGHTS.values()),
        "explanation": {
            "us": "US markets (S&P 500, Nasdaq) - primary trend setter",
            "domestic": "Indian markets (Nifty history, FII/DII flows)",
            "eu": "European markets - affects mid-day volatility",
            "asia": "Asian markets - predicts opening gap",
            "commodity": "Gold/Crude - hedge and inflation signals",
            "vix": "Fear index - volatility predictor",
            "geopolitics": "News sentiment - volatility multiplier",
        },
    }


@router.get(
    "/indicators/explain",
    summary="Explain technical indicators",
    response_description="Description of each indicator",
)
def explain_indicators() -> Dict[str, Any]:
    """
    Get explanations for all technical indicators used.
    """
    return {
        "indicators": {
            "rsi_14": {
                "name": "Relative Strength Index (14-period)",
                "range": "0-100",
                "interpretation": {
                    ">70": "Overbought - potential reversal down",
                    "<30": "Oversold - potential reversal up",
                    "30-70": "Neutral zone",
                },
            },
            "macd": {
                "name": "Moving Average Convergence Divergence",
                "components": ["MACD Line", "Signal Line", "Histogram"],
                "interpretation": {
                    "macd > signal": "Bullish momentum",
                    "macd < signal": "Bearish momentum",
                    "histogram > 0": "Strengthening trend",
                },
            },
            "bb_position": {
                "name": "Bollinger Band Position",
                "range": "0-1",
                "interpretation": {
                    ">0.8": "Near upper band - overbought",
                    "<0.2": "Near lower band - oversold",
                    "0.4-0.6": "Near middle band - neutral",
                },
            },
            "momentum_5d": {
                "name": "5-Day Momentum",
                "interpretation": "Percentage change over last 5 days",
            },
            "vol_20d": {
                "name": "20-Day Volatility",
                "interpretation": "Standard deviation of returns - higher = more volatile",
            },
        },
    }
