"""
SQLAlchemy Database Models
Defines all database tables for Artha.ai
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    BigInteger,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from db.database import Base


# =============================================================================
# MARKET DATA MODELS
# =============================================================================


class MarketDataDaily(Base):
    """
    Daily OHLC data for all global indices and instruments.
    Stores data from yfinance for US, EU, Asia, and Commodities.
    """
    __tablename__ = "market_data_daily"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Instrument identification
    symbol = Column(String(20), nullable=False, index=True)
    name = Column(String(100), nullable=True)
    node = Column(String(20), nullable=True)  # us, eu, asia, commodity, domestic
    
    # Date
    date = Column(Date, nullable=False, index=True)
    
    # OHLC Data
    open = Column(Float, nullable=True)
    high = Column(Float, nullable=True)
    low = Column(Float, nullable=True)
    close = Column(Float, nullable=True)
    adj_close = Column(Float, nullable=True)
    volume = Column(BigInteger, nullable=True)
    
    # Calculated fields
    pct_change = Column(Float, nullable=True)  # Daily % change
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Unique constraint: one record per symbol per day
    __table_args__ = (
        UniqueConstraint('symbol', 'date', name='uix_symbol_date'),
        Index('ix_market_data_symbol_date', 'symbol', 'date'),
    )

    def __repr__(self):
        return f"<MarketDataDaily(symbol={self.symbol}, date={self.date}, close={self.close})>"

    def to_dict(self):
        return {
            "id": self.id,
            "symbol": self.symbol,
            "name": self.name,
            "node": self.node,
            "date": self.date.isoformat() if self.date else None,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "adj_close": self.adj_close,
            "volume": self.volume,
            "pct_change": self.pct_change,
        }


class MarketDataIntraday(Base):
    """
    Intraday price data for real-time tracking.
    Used for SGX Nifty and live market monitoring.
    """
    __tablename__ = "market_data_intraday"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    price = Column(Float, nullable=False)
    volume = Column(BigInteger, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('ix_intraday_symbol_time', 'symbol', 'timestamp'),
    )

    def __repr__(self):
        return f"<MarketDataIntraday(symbol={self.symbol}, price={self.price})>"


# =============================================================================
# INSTITUTIONAL FLOW DATA
# =============================================================================


class InstitutionalFlow(Base):
    """
    FII/DII daily flow data from NSE India.
    """
    __tablename__ = "institutional_flows"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    date = Column(Date, nullable=False, unique=True, index=True)
    
    # FII (Foreign Institutional Investors)
    fii_buy = Column(Float, nullable=True)  # in Crores
    fii_sell = Column(Float, nullable=True)
    fii_net = Column(Float, nullable=True)
    
    # DII (Domestic Institutional Investors)
    dii_buy = Column(Float, nullable=True)
    dii_sell = Column(Float, nullable=True)
    dii_net = Column(Float, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<InstitutionalFlow(date={self.date}, fii_net={self.fii_net})>"


# =============================================================================
# NEWS & SENTIMENT
# =============================================================================


class NewsHeadline(Base):
    """
    News headlines with sentiment scores.
    Used for geopolitical sentiment analysis.
    """
    __tablename__ = "news_headlines"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    source = Column(String(50), nullable=True)
    headline = Column(Text, nullable=False)
    url = Column(Text, nullable=True)
    published_at = Column(DateTime, nullable=True, index=True)
    
    # Sentiment analysis results
    sentiment_score = Column(Float, nullable=True)  # -1.0 to +1.0
    sentiment_label = Column(String(20), nullable=True)  # POSITIVE, NEGATIVE, NEUTRAL
    
    # Processing metadata
    processed_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('ix_news_published', 'published_at'),
    )

    def __repr__(self):
        return f"<NewsHeadline(headline={self.headline[:50]}..., sentiment={self.sentiment_score})>"


# =============================================================================
# PREDICTIONS
# =============================================================================


class Prediction(Base):
    """
    Daily Nifty 50 predictions and actual results.
    Tracks model performance over time.
    """
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Prediction target
    prediction_date = Column(Date, nullable=False, unique=True, index=True)
    generated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Prediction output
    trend = Column(String(10), nullable=False)  # BULLISH, BEARISH, NEUTRAL
    probability = Column(Float, nullable=False)  # 0-100
    confidence_low = Column(Float, nullable=True)  # Lower bound of CI
    confidence_high = Column(Float, nullable=True)  # Upper bound of CI
    expected_low = Column(Float, nullable=True)  # Expected Nifty low
    expected_high = Column(Float, nullable=True)  # Expected Nifty high
    
    # Model metadata
    regime = Column(String(10), nullable=True)  # BULL, BEAR, SIDEWAYS
    model_version = Column(String(20), nullable=True)
    
    # Node contributions (JSON-like storage as text for SQLite compatibility)
    node_contributions = Column(Text, nullable=True)
    
    # Actual results (filled after market close)
    actual_open = Column(Float, nullable=True)
    actual_high = Column(Float, nullable=True)
    actual_low = Column(Float, nullable=True)
    actual_close = Column(Float, nullable=True)
    actual_change_pct = Column(Float, nullable=True)
    
    # Prediction accuracy
    direction_correct = Column(Boolean, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Prediction(date={self.prediction_date}, trend={self.trend}, prob={self.probability})>"

    def to_dict(self):
        return {
            "prediction_date": self.prediction_date.isoformat() if self.prediction_date else None,
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
            "trend": self.trend,
            "probability": self.probability,
            "confidence_interval": {
                "low": self.confidence_low,
                "high": self.confidence_high,
            },
            "expected_range": {
                "low": self.expected_low,
                "high": self.expected_high,
            },
            "regime": self.regime,
            "model_version": self.model_version,
            "actual": {
                "open": self.actual_open,
                "high": self.actual_high,
                "low": self.actual_low,
                "close": self.actual_close,
                "change_pct": self.actual_change_pct,
            } if self.actual_close else None,
            "direction_correct": self.direction_correct,
        }


# =============================================================================
# FEATURE STORE
# =============================================================================


class FeatureStore(Base):
    """
    Stores computed features for each prediction date.
    Useful for debugging and model retraining.
    """
    __tablename__ = "feature_store"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    date = Column(Date, nullable=False, unique=True, index=True)
    
    # Features stored as JSON text (SQLite compatible)
    features_json = Column(Text, nullable=False)
    
    # Node scores
    node_scores_json = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<FeatureStore(date={self.date})>"


# =============================================================================
# INDEX CONFIGURATION
# =============================================================================


class IndexConfig(Base):
    """
    Configuration for tracked indices/instruments.
    Defines symbols, nodes, and weights.
    """
    __tablename__ = "index_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    symbol = Column(String(20), nullable=False, unique=True)
    name = Column(String(100), nullable=False)
    node = Column(String(20), nullable=False)  # us, eu, asia, commodity, domestic, vix
    
    # Weight within the node (0-1)
    weight = Column(Float, default=1.0)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<IndexConfig(symbol={self.symbol}, node={self.node})>"
