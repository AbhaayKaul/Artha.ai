"""
Feature Engineering / Processor Service
Transforms raw market data into ML-ready features
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from db.models import FeatureStore, IndexConfig, MarketDataDaily
from services.collector import NODE_WEIGHTS
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


# =============================================================================
# TECHNICAL INDICATORS
# =============================================================================


class TechnicalIndicators:
    """
    Calculate technical indicators for market data.
    """
    
    @staticmethod
    def calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index (RSI).
        
        RSI = 100 - (100 / (1 + RS))
        RS = Average Gain / Average Loss
        
        Args:
            prices: Series of closing prices
            period: RSI period (default: 14)
        
        Returns:
            Series of RSI values (0-100)
        """
        delta = prices.diff()
        
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        
        avg_gain = gain.rolling(window=period, min_periods=1).mean()
        avg_loss = loss.rolling(window=period, min_periods=1).mean()
        
        rs = avg_gain / avg_loss.replace(0, np.inf)
        rsi = 100 - (100 / (1 + rs))
        
        return rsi.fillna(50)  # Default to neutral
    
    @staticmethod
    def calculate_macd(
        prices: pd.Series,
        fast_period: int = 12,
        slow_period: int = 26,
        signal_period: int = 9,
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        Calculate MACD (Moving Average Convergence Divergence).
        
        Args:
            prices: Series of closing prices
            fast_period: Fast EMA period (default: 12)
            slow_period: Slow EMA period (default: 26)
            signal_period: Signal line period (default: 9)
        
        Returns:
            Tuple of (MACD line, Signal line, Histogram)
        """
        ema_fast = prices.ewm(span=fast_period, adjust=False).mean()
        ema_slow = prices.ewm(span=slow_period, adjust=False).mean()
        
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
        histogram = macd_line - signal_line
        
        return macd_line, signal_line, histogram
    
    @staticmethod
    def calculate_bollinger_bands(
        prices: pd.Series,
        period: int = 20,
        std_dev: float = 2.0,
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        Calculate Bollinger Bands.
        
        Args:
            prices: Series of closing prices
            period: Moving average period (default: 20)
            std_dev: Standard deviation multiplier (default: 2.0)
        
        Returns:
            Tuple of (Upper band, Middle band, Lower band)
        """
        middle = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        
        upper = middle + (std_dev * std)
        lower = middle - (std_dev * std)
        
        return upper, middle, lower
    
    @staticmethod
    def calculate_bollinger_position(
        prices: pd.Series,
        period: int = 20,
        std_dev: float = 2.0,
    ) -> pd.Series:
        """
        Calculate position within Bollinger Bands (0-1).
        
        0 = at lower band, 0.5 = at middle, 1 = at upper band
        """
        upper, middle, lower = TechnicalIndicators.calculate_bollinger_bands(
            prices, period, std_dev
        )
        
        band_width = upper - lower
        position = (prices - lower) / band_width.replace(0, np.inf)
        
        return position.clip(0, 1).fillna(0.5)
    
    @staticmethod
    def calculate_sma(prices: pd.Series, period: int) -> pd.Series:
        """Calculate Simple Moving Average."""
        return prices.rolling(window=period, min_periods=1).mean()
    
    @staticmethod
    def calculate_ema(prices: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average."""
        return prices.ewm(span=period, adjust=False).mean()
    
    @staticmethod
    def calculate_atr(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        period: int = 14,
    ) -> pd.Series:
        """
        Calculate Average True Range (ATR).
        Measures volatility.
        """
        prev_close = close.shift(1)
        
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = true_range.rolling(window=period, min_periods=1).mean()
        
        return atr


# =============================================================================
# FEATURE GENERATOR
# =============================================================================


class FeatureGenerator:
    """
    Generate features from market data for ML model.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.ti = TechnicalIndicators()
    
    def get_symbol_data(
        self,
        symbol: str,
        days: int = 60,
    ) -> Optional[pd.DataFrame]:
        """
        Get historical data for a symbol as DataFrame.
        """
        start_date = datetime.now() - timedelta(days=days)
        
        records = self.db.query(MarketDataDaily).filter(
            MarketDataDaily.symbol == symbol,
            MarketDataDaily.date >= start_date.date(),
        ).order_by(MarketDataDaily.date.asc()).all()
        
        if not records:
            return None
        
        data = [{
            "date": r.date,
            "open": r.open,
            "high": r.high,
            "low": r.low,
            "close": r.close,
            "volume": r.volume,
            "pct_change": r.pct_change,
        } for r in records]
        
        df = pd.DataFrame(data)
        df["date"] = pd.to_datetime(df["date"])
        df.set_index("date", inplace=True)
        
        return df
    
    def calculate_technical_features(
        self,
        df: pd.DataFrame,
        prefix: str = "",
    ) -> Dict[str, float]:
        """
        Calculate technical indicators for a DataFrame.
        
        Args:
            df: DataFrame with OHLC data
            prefix: Prefix for feature names (e.g., "nifty_", "sp500_")
        
        Returns:
            Dictionary of feature name -> value (latest values)
        """
        if df is None or df.empty:
            return {}
        
        features = {}
        close = df["close"]
        
        # RSI
        rsi = self.ti.calculate_rsi(close, period=14)
        features[f"{prefix}rsi_14"] = rsi.iloc[-1] if len(rsi) > 0 else 50
        
        # MACD
        macd_line, signal_line, histogram = self.ti.calculate_macd(close)
        features[f"{prefix}macd"] = macd_line.iloc[-1] if len(macd_line) > 0 else 0
        features[f"{prefix}macd_signal"] = signal_line.iloc[-1] if len(signal_line) > 0 else 0
        features[f"{prefix}macd_hist"] = histogram.iloc[-1] if len(histogram) > 0 else 0
        
        # Bollinger Band position
        bb_pos = self.ti.calculate_bollinger_position(close)
        features[f"{prefix}bb_position"] = bb_pos.iloc[-1] if len(bb_pos) > 0 else 0.5
        
        # Moving averages
        sma_20 = self.ti.calculate_sma(close, 20)
        sma_50 = self.ti.calculate_sma(close, 50)
        
        if len(close) > 0 and len(sma_20) > 0:
            features[f"{prefix}above_sma20"] = 1 if close.iloc[-1] > sma_20.iloc[-1] else 0
        if len(close) > 0 and len(sma_50) > 0:
            features[f"{prefix}above_sma50"] = 1 if close.iloc[-1] > sma_50.iloc[-1] else 0
        
        # Volatility (ATR as % of price)
        if "high" in df.columns and "low" in df.columns:
            atr = self.ti.calculate_atr(df["high"], df["low"], close)
            if len(atr) > 0 and close.iloc[-1] > 0:
                features[f"{prefix}atr_pct"] = (atr.iloc[-1] / close.iloc[-1]) * 100
        
        return features
    
    def calculate_lag_features(
        self,
        df: pd.DataFrame,
        prefix: str = "",
        lags: List[int] = [1, 2, 3, 5],
    ) -> Dict[str, float]:
        """
        Calculate lag features (past returns).
        
        Args:
            df: DataFrame with price data
            prefix: Prefix for feature names
            lags: List of lag periods
        
        Returns:
            Dictionary of lag features
        """
        if df is None or df.empty:
            return {}
        
        features = {}
        close = df["close"]
        
        for lag in lags:
            if len(close) > lag:
                pct_change = ((close.iloc[-1] / close.iloc[-1-lag]) - 1) * 100
                features[f"{prefix}return_lag_{lag}"] = pct_change
            else:
                features[f"{prefix}return_lag_{lag}"] = 0
        
        # Rolling volatility (std of returns)
        if len(close) >= 5:
            returns = close.pct_change()
            features[f"{prefix}vol_5d"] = returns.tail(5).std() * 100
        if len(close) >= 20:
            returns = close.pct_change()
            features[f"{prefix}vol_20d"] = returns.tail(20).std() * 100
        
        # Momentum (rate of change)
        if len(close) >= 5:
            features[f"{prefix}momentum_5d"] = ((close.iloc[-1] / close.iloc[-5]) - 1) * 100
        if len(close) >= 20:
            features[f"{prefix}momentum_20d"] = ((close.iloc[-1] / close.iloc[-20]) - 1) * 100
        
        return features
    
    def calculate_node_score(
        self,
        node: str,
        symbols_data: Dict[str, Dict[str, float]],
    ) -> float:
        """
        Calculate weighted score for a node.
        
        Args:
            node: Node name (us, eu, asia, etc.)
            symbols_data: Dictionary of symbol -> {features}
        
        Returns:
            Weighted node score (-100 to +100)
        """
        # Get index configs for this node
        configs = self.db.query(IndexConfig).filter(
            IndexConfig.node == node,
            IndexConfig.is_active == True,
        ).all()
        
        if not configs:
            return 0
        
        total_weight = 0
        weighted_score = 0
        
        for config in configs:
            symbol = config.symbol
            weight = config.weight
            
            if symbol not in symbols_data:
                continue
            
            data = symbols_data[symbol]
            
            # Use latest return as the primary signal
            latest_return = data.get("return_lag_1", 0)
            
            # Adjust based on RSI (overbought/oversold)
            rsi = data.get("rsi_14", 50)
            rsi_factor = 1.0
            if rsi > 70:  # Overbought - reduce bullish signal
                rsi_factor = 0.8
            elif rsi < 30:  # Oversold - reduce bearish signal
                rsi_factor = 0.8
            
            # Adjust based on MACD
            macd_hist = data.get("macd_hist", 0)
            macd_factor = 1.0 if macd_hist > 0 else 0.9
            
            # Calculate symbol score
            symbol_score = latest_return * rsi_factor * macd_factor
            
            weighted_score += symbol_score * weight
            total_weight += weight
        
        if total_weight == 0:
            return 0
        
        return weighted_score / total_weight
    
    def generate_features_for_date(
        self,
        target_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Generate all features for a prediction date.
        
        Args:
            target_date: Date to generate features for (default: today)
        
        Returns:
            Dictionary containing all features and node scores
        """
        if target_date is None:
            target_date = datetime.now()
        
        logger.info(f"Generating features for {target_date.date()}...")
        
        features = {}
        node_scores = {}
        symbols_data = {}
        
        # Get all active indices
        configs = self.db.query(IndexConfig).filter(
            IndexConfig.is_active == True
        ).all()
        
        # Process each symbol
        for config in configs:
            symbol = config.symbol
            prefix = self._get_prefix(symbol)
            
            # Get historical data
            df = self.get_symbol_data(symbol, days=60)
            
            if df is None or df.empty:
                logger.warning(f"No data for {symbol}")
                continue
            
            # Calculate features
            tech_features = self.calculate_technical_features(df, prefix)
            lag_features = self.calculate_lag_features(df, prefix)
            
            # Store for node score calculation
            symbol_features = {**tech_features, **lag_features}
            symbols_data[symbol] = symbol_features
            
            # Add to main features dict
            features.update(symbol_features)
        
        # Calculate node scores
        for node in NODE_WEIGHTS.keys():
            if node == "geopolitics":
                # Sentiment score - placeholder for now
                node_scores[node] = 0
            else:
                score = self.calculate_node_score(node, symbols_data)
                node_scores[node] = round(score, 4)
        
        # Calculate weighted total score
        total_score = sum(
            node_scores.get(node, 0) * weight
            for node, weight in NODE_WEIGHTS.items()
        )
        
        # Add calendar features
        calendar_features = self._get_calendar_features(target_date)
        features.update(calendar_features)
        
        # Add node scores to features
        for node, score in node_scores.items():
            features[f"node_{node}_score"] = score
        
        features["total_weighted_score"] = round(total_score, 4)
        
        result = {
            "date": target_date.date().isoformat(),
            "features": features,
            "node_scores": node_scores,
            "total_score": round(total_score, 4),
            "feature_count": len(features),
        }
        
        logger.info(f"Generated {len(features)} features, total score: {total_score:.2f}")
        
        return result
    
    def _get_prefix(self, symbol: str) -> str:
        """Get feature name prefix for a symbol."""
        prefix_map = {
            "^GSPC": "sp500_",
            "^NDX": "nasdaq_",
            "^DJI": "dow_",
            "DX-Y.NYB": "dxy_",
            "^TNX": "treasury_",
            "^NSEI": "nifty_",
            "^NSEBANK": "banknifty_",
            "^INDIAVIX": "indiavix_",
            "^GDAXI": "dax_",
            "^FTSE": "ftse_",
            "^FCHI": "cac_",
            "^N225": "nikkei_",
            "^KS11": "kospi_",
            "^HSI": "hsi_",
            "000001.SS": "shanghai_",
            "GC=F": "gold_",
            "SI=F": "silver_",
            "BZ=F": "crude_",
            "HG=F": "copper_",
            "^VIX": "vix_",
        }
        return prefix_map.get(symbol, symbol.replace("^", "").replace("=", "").lower() + "")
    
    def _get_calendar_features(self, date: datetime) -> Dict[str, int]:
        """Get calendar-based features."""
        features = {
            "day_of_week": date.weekday(),  # 0=Monday, 4=Friday
            "month": date.month,
            "is_monday": 1 if date.weekday() == 0 else 0,
            "is_friday": 1 if date.weekday() == 4 else 0,
            "is_month_start": 1 if date.day <= 5 else 0,
            "is_month_end": 1 if date.day >= 25 else 0,
            "is_quarter_end": 1 if date.month in [3, 6, 9, 12] and date.day >= 25 else 0,
        }
        
        # India Budget month (February)
        features["is_budget_month"] = 1 if date.month == 2 else 0
        
        # F&O Expiry week (last Thursday of month - approximate)
        features["is_expiry_week"] = 1 if date.day >= 22 else 0
        
        return features
    
    def save_features(self, features_result: Dict[str, Any]) -> bool:
        """
        Save generated features to the database.
        
        Args:
            features_result: Result from generate_features_for_date()
        
        Returns:
            True if saved successfully
        """
        try:
            date_str = features_result["date"]
            date = datetime.strptime(date_str, "%Y-%m-%d").date()
            
            # Check if already exists
            existing = self.db.query(FeatureStore).filter(
                FeatureStore.date == date
            ).first()
            
            if existing:
                # Update
                existing.features_json = json.dumps(features_result["features"])
                existing.node_scores_json = json.dumps(features_result["node_scores"])
            else:
                # Insert
                record = FeatureStore(
                    date=date,
                    features_json=json.dumps(features_result["features"]),
                    node_scores_json=json.dumps(features_result["node_scores"]),
                )
                self.db.add(record)
            
            self.db.commit()
            logger.info(f"Saved features for {date}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving features: {e}")
            self.db.rollback()
            return False

    # =========================================================================
    # TRAINING DATA GENERATION (BULK FEATURES + LABELS)
    # =========================================================================
    
    def get_all_symbol_data(
        self,
        symbol: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Optional[pd.DataFrame]:
        """
        Get ALL historical data for a symbol as DataFrame.
        
        Args:
            symbol: Symbol to fetch
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            DataFrame with all historical data
        """
        query = self.db.query(MarketDataDaily).filter(
            MarketDataDaily.symbol == symbol
        )
        
        if start_date:
            query = query.filter(MarketDataDaily.date >= start_date.date())
        if end_date:
            query = query.filter(MarketDataDaily.date <= end_date.date())
        
        records = query.order_by(MarketDataDaily.date.asc()).all()
        
        if not records:
            return None
        
        data = [{
            "date": r.date,
            "open": r.open,
            "high": r.high,
            "low": r.low,
            "close": r.close,
            "volume": r.volume,
            "pct_change": r.pct_change,
        } for r in records]
        
        df = pd.DataFrame(data)
        df["date"] = pd.to_datetime(df["date"])
        df.set_index("date", inplace=True)
        
        return df
    
    def calculate_technical_features_series(
        self,
        df: pd.DataFrame,
        prefix: str = "",
    ) -> pd.DataFrame:
        """
        Calculate technical indicators for ALL rows in DataFrame.
        
        Args:
            df: DataFrame with OHLC data
            prefix: Prefix for feature names
        
        Returns:
            DataFrame with technical features for all dates
        """
        if df is None or df.empty:
            return pd.DataFrame()
        
        features_df = pd.DataFrame(index=df.index)
        close = df["close"]
        
        # RSI
        rsi = self.ti.calculate_rsi(close, period=14)
        features_df[f"{prefix}rsi_14"] = rsi
        
        # MACD
        macd_line, signal_line, histogram = self.ti.calculate_macd(close)
        features_df[f"{prefix}macd"] = macd_line
        features_df[f"{prefix}macd_signal"] = signal_line
        features_df[f"{prefix}macd_hist"] = histogram
        
        # Bollinger Band position
        bb_pos = self.ti.calculate_bollinger_position(close)
        features_df[f"{prefix}bb_position"] = bb_pos
        
        # Moving averages
        sma_20 = self.ti.calculate_sma(close, 20)
        sma_50 = self.ti.calculate_sma(close, 50)
        features_df[f"{prefix}above_sma20"] = (close > sma_20).astype(int)
        features_df[f"{prefix}above_sma50"] = (close > sma_50).astype(int)
        
        # Volatility (ATR as % of price)
        if "high" in df.columns and "low" in df.columns:
            atr = self.ti.calculate_atr(df["high"], df["low"], close)
            features_df[f"{prefix}atr_pct"] = (atr / close) * 100
        
        return features_df
    
    def calculate_lag_features_series(
        self,
        df: pd.DataFrame,
        prefix: str = "",
        lags: List[int] = [1, 2, 3, 5],
    ) -> pd.DataFrame:
        """
        Calculate lag features for ALL rows in DataFrame.
        
        Args:
            df: DataFrame with price data
            prefix: Prefix for feature names
            lags: List of lag periods
        
        Returns:
            DataFrame with lag features for all dates
        """
        if df is None or df.empty:
            return pd.DataFrame()
        
        features_df = pd.DataFrame(index=df.index)
        close = df["close"]
        
        # Daily returns
        returns = close.pct_change() * 100
        
        # Lag returns (percentage change from N days ago)
        for lag in lags:
            features_df[f"{prefix}return_lag_{lag}"] = ((close / close.shift(lag)) - 1) * 100
        
        # Rolling volatility
        features_df[f"{prefix}vol_5d"] = returns.rolling(5).std()
        features_df[f"{prefix}vol_20d"] = returns.rolling(20).std()
        
        # Momentum
        features_df[f"{prefix}momentum_5d"] = ((close / close.shift(5)) - 1) * 100
        features_df[f"{prefix}momentum_20d"] = ((close / close.shift(20)) - 1) * 100
        
        return features_df
    
    def create_target_labels(
        self,
        nifty_df: pd.DataFrame,
        threshold_pct: float = 0.25,
    ) -> pd.DataFrame:
        """
        Create target labels (Y) from Nifty data.
        
        Labels are based on next-day return:
        - BULLISH (1): Next day return > threshold
        - BEARISH (-1): Next day return < -threshold
        - NEUTRAL (0): Otherwise
        
        Args:
            nifty_df: DataFrame with Nifty OHLC data
            threshold_pct: Percentage threshold for classification (default 0.25%)
        
        Returns:
            DataFrame with target labels
        """
        close = nifty_df["close"]
        
        # Calculate next-day return (shift -1 to get future return)
        next_day_return = ((close.shift(-1) / close) - 1) * 100
        
        # Create labels
        labels = pd.DataFrame(index=nifty_df.index)
        labels["next_day_return"] = next_day_return
        labels["target"] = 0  # Default NEUTRAL
        labels.loc[next_day_return > threshold_pct, "target"] = 1   # BULLISH
        labels.loc[next_day_return < -threshold_pct, "target"] = -1  # BEARISH
        
        # Text labels for convenience
        labels["target_label"] = labels["target"].map({
            1: "BULLISH",
            0: "NEUTRAL",
            -1: "BEARISH"
        })
        
        return labels
    
    def generate_training_data(
        self,
        min_history_days: int = 60,
        threshold_pct: float = 0.25,
    ) -> Dict[str, Any]:
        """
        Generate complete training dataset with features and labels.
        
        This method:
        1. Fetches all historical data for all symbols
        2. Calculates features (technical indicators, lags) for ALL dates
        3. Creates target labels from Nifty's next-day returns
        4. Returns a complete training dataset
        
        Args:
            min_history_days: Minimum days of history required before including a date
            threshold_pct: Return threshold for BULLISH/BEARISH classification
        
        Returns:
            Dictionary with training data, stats, and metadata
        """
        logger.info("Generating training data for all historical dates...")
        
        # Get all active indices
        configs = self.db.query(IndexConfig).filter(
            IndexConfig.is_active == True
        ).all()
        
        # Fetch all data for each symbol and calculate features
        all_features = {}
        
        for config in configs:
            symbol = config.symbol
            prefix = self._get_prefix(symbol)
            
            logger.info(f"Processing {symbol}...")
            
            # Get ALL historical data
            df = self.get_all_symbol_data(symbol)
            
            if df is None or df.empty:
                logger.warning(f"No data for {symbol}")
                continue
            
            # Calculate features for all dates
            tech_features = self.calculate_technical_features_series(df, prefix)
            lag_features = self.calculate_lag_features_series(df, prefix)
            
            # Combine features
            symbol_features = pd.concat([tech_features, lag_features], axis=1)
            all_features[symbol] = symbol_features
            
            logger.info(f"  {symbol}: {len(symbol_features)} rows, {len(symbol_features.columns)} features")
        
        if not all_features:
            return {"status": "error", "message": "No data available"}
        
        # Get Nifty data for target labels
        nifty_df = self.get_all_symbol_data("^NSEI")
        if nifty_df is None or nifty_df.empty:
            return {"status": "error", "message": "No Nifty data available for labels"}
        
        # Create target labels
        labels_df = self.create_target_labels(nifty_df, threshold_pct)
        
        # Find common dates across all symbols
        common_dates = labels_df.index
        for symbol, features in all_features.items():
            common_dates = common_dates.intersection(features.index)
        
        logger.info(f"Found {len(common_dates)} common trading days")
        
        # Combine all features into one DataFrame
        training_df = pd.DataFrame(index=common_dates)
        
        for symbol, features in all_features.items():
            # Only include dates that are common
            common_features = features.loc[features.index.isin(common_dates)]
            for col in common_features.columns:
                training_df[col] = common_features[col]
        
        # Add calendar features
        training_df["day_of_week"] = training_df.index.dayofweek
        training_df["month"] = training_df.index.month
        training_df["is_monday"] = (training_df.index.dayofweek == 0).astype(int)
        training_df["is_friday"] = (training_df.index.dayofweek == 4).astype(int)
        training_df["is_month_start"] = (training_df.index.day <= 5).astype(int)
        training_df["is_month_end"] = (training_df.index.day >= 25).astype(int)
        training_df["is_quarter_end"] = (
            (training_df.index.month.isin([3, 6, 9, 12])) & 
            (training_df.index.day >= 25)
        ).astype(int)
        training_df["is_budget_month"] = (training_df.index.month == 2).astype(int)
        training_df["is_expiry_week"] = (training_df.index.day >= 22).astype(int)
        
        # Add target labels
        training_df["target"] = labels_df.loc[training_df.index, "target"]
        training_df["next_day_return"] = labels_df.loc[training_df.index, "next_day_return"]
        
        # Drop rows with NaN values (from initial periods)
        initial_rows = len(training_df)
        training_df = training_df.dropna()
        
        # Also drop the last row (no next-day return for it)
        training_df = training_df.iloc[:-1]
        
        final_rows = len(training_df)
        
        logger.info(f"Training data: {final_rows} samples, {len(training_df.columns)} columns")
        
        # Calculate label distribution
        label_counts = training_df["target"].value_counts().to_dict()
        
        result = {
            "status": "success",
            "rows": final_rows,
            "columns": len(training_df.columns),
            "date_range": {
                "start": training_df.index.min().strftime("%Y-%m-%d"),
                "end": training_df.index.max().strftime("%Y-%m-%d"),
            },
            "label_distribution": {
                "BULLISH": int(label_counts.get(1, 0)),
                "NEUTRAL": int(label_counts.get(0, 0)),
                "BEARISH": int(label_counts.get(-1, 0)),
            },
            "dropped_rows": initial_rows - final_rows,
            "feature_columns": [c for c in training_df.columns if c not in ["target", "next_day_return"]],
            "data": training_df,
        }
        
        return result
    
    def export_training_csv(self, output_path: str = "training_data.csv") -> str:
        """
        Generate training data and export to CSV.
        
        Args:
            output_path: Path to save the CSV file
        
        Returns:
            Path to the saved CSV file
        """
        result = self.generate_training_data()
        
        if result["status"] != "success":
            raise ValueError(result.get("message", "Failed to generate training data"))
        
        df = result["data"]
        df.to_csv(output_path)
        
        logger.info(f"Exported training data to {output_path}")
        return output_path