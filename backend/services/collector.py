"""
Market Data Collector Service
Fetches OHLC data from yfinance for all configured indices
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session
from sqlalchemy import and_

from db.models import MarketDataDaily, IndexConfig

logger = logging.getLogger(__name__)


# =============================================================================
# SYMBOL MAPPINGS & CONFIGURATIONS
# =============================================================================

# Node weights as per HLD
NODE_WEIGHTS = {
    "us": 0.35,
    "domestic": 0.20,
    "eu": 0.12,
    "asia": 0.10,
    "commodity": 0.10,
    "vix": 0.08,
    "geopolitics": 0.05,
}

# Human-readable names for symbols
SYMBOL_NAMES = {
    # US Node
    "^GSPC": "S&P 500",
    "^NDX": "Nasdaq 100",
    "^DJI": "Dow Jones",
    "DX-Y.NYB": "US Dollar Index",
    "^TNX": "10Y Treasury Yield",
    "ES=F": "S&P 500 Futures",
    "NQ=F": "Nasdaq Futures",
    
    # Domestic Node
    "^NSEI": "Nifty 50",
    "^NSEBANK": "Bank Nifty",
    "^INDIAVIX": "India VIX",
    
    # EU Node
    "^GDAXI": "DAX (Germany)",
    "^FTSE": "FTSE 100 (UK)",
    "^FCHI": "CAC 40 (France)",
    "^STOXX50E": "Euro Stoxx 50",
    
    # Asia Node
    "^N225": "Nikkei 225 (Japan)",
    "^KS11": "KOSPI (Korea)",
    "^HSI": "Hang Seng (HK)",
    "000001.SS": "Shanghai Composite",
    
    # Commodity Node
    "GC=F": "Gold Futures",
    "SI=F": "Silver Futures",
    "BZ=F": "Brent Crude",
    "CL=F": "WTI Crude",
    "HG=F": "Copper Futures",
    
    # VIX Node
    "^VIX": "CBOE VIX",
}


# =============================================================================
# DATA COLLECTOR CLASS
# =============================================================================


class MarketDataCollector:
    """
    Collects market data from yfinance and stores in database.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_configured_symbols(self, node: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get list of configured symbols from database.
        
        Args:
            node: Optional filter by node (us, eu, asia, etc.)
        
        Returns:
            List of symbol configurations
        """
        query = self.db.query(IndexConfig).filter(IndexConfig.is_active == True)
        
        if node:
            query = query.filter(IndexConfig.node == node)
        
        configs = query.all()
        
        return [
            {
                "symbol": c.symbol,
                "name": c.name,
                "node": c.node,
                "weight": c.weight,
            }
            for c in configs
        ]
    
    def fetch_single_symbol(
        self,
        symbol: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Optional[pd.DataFrame]:
        """
        Fetch OHLC data for a single symbol.
        
        Args:
            symbol: Yahoo Finance symbol (e.g., "^GSPC")
            start_date: Start date (default: 30 days ago)
            end_date: End date (default: today)
        
        Returns:
            DataFrame with OHLC data or None if failed
        """
        if not start_date:
            start_date = datetime.now() - timedelta(days=30)
        if not end_date:
            end_date = datetime.now()
        
        try:
            logger.info(f"Fetching data for {symbol}...")
            
            ticker = yf.Ticker(symbol)
            df = ticker.history(
                start=start_date.strftime("%Y-%m-%d"),
                end=end_date.strftime("%Y-%m-%d"),
                auto_adjust=True,
            )
            
            if df.empty:
                logger.warning(f"No data returned for {symbol}")
                return None
            
            # Reset index to make Date a column
            df = df.reset_index()
            
            # Rename columns to lowercase
            df.columns = [c.lower() for c in df.columns]
            
            # Add symbol column
            df["symbol"] = symbol
            
            # Calculate percentage change
            df["pct_change"] = df["close"].pct_change() * 100
            
            logger.info(f"Fetched {len(df)} rows for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching {symbol}: {e}")
            return None
    
    def fetch_multiple_symbols(
        self,
        symbols: List[str],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch OHLC data for multiple symbols.
        
        Args:
            symbols: List of Yahoo Finance symbols
            start_date: Start date
            end_date: End date
        
        Returns:
            Dictionary of symbol -> DataFrame
        """
        results = {}
        
        for symbol in symbols:
            df = self.fetch_single_symbol(symbol, start_date, end_date)
            if df is not None:
                results[symbol] = df
        
        return results
    
    def fetch_node_data(
        self,
        node: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch data for all symbols in a node.
        
        Args:
            node: Node name (us, eu, asia, commodity, domestic, vix)
            start_date: Start date
            end_date: End date
        
        Returns:
            Dictionary of symbol -> DataFrame
        """
        configs = self.get_configured_symbols(node=node)
        symbols = [c["symbol"] for c in configs]
        
        logger.info(f"Fetching {len(symbols)} symbols for {node} node...")
        return self.fetch_multiple_symbols(symbols, start_date, end_date)
    
    def fetch_all_data(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch data for all configured symbols.
        
        Args:
            start_date: Start date
            end_date: End date
        
        Returns:
            Dictionary of symbol -> DataFrame
        """
        configs = self.get_configured_symbols()
        symbols = [c["symbol"] for c in configs]
        
        logger.info(f"Fetching {len(symbols)} total symbols...")
        return self.fetch_multiple_symbols(symbols, start_date, end_date)
    
    def save_to_database(
        self,
        data: Dict[str, pd.DataFrame],
        node_mapping: Optional[Dict[str, str]] = None,
    ) -> Dict[str, int]:
        """
        Save fetched data to database.
        
        Args:
            data: Dictionary of symbol -> DataFrame
            node_mapping: Optional mapping of symbol -> node
        
        Returns:
            Dictionary with counts of saved/updated records
        """
        stats = {"inserted": 0, "updated": 0, "errors": 0}
        
        # Build node mapping from config if not provided
        if not node_mapping:
            configs = self.get_configured_symbols()
            node_mapping = {c["symbol"]: c["node"] for c in configs}
        
        for symbol, df in data.items():
            node = node_mapping.get(symbol, "unknown")
            name = SYMBOL_NAMES.get(symbol, symbol)
            
            for _, row in df.iterrows():
                try:
                    # Convert date
                    if isinstance(row["date"], pd.Timestamp):
                        date = row["date"].date()
                    else:
                        date = row["date"]
                    
                    # Check if record exists
                    existing = self.db.query(MarketDataDaily).filter(
                        and_(
                            MarketDataDaily.symbol == symbol,
                            MarketDataDaily.date == date,
                        )
                    ).first()
                    
                    if existing:
                        # Update existing record
                        existing.open = row.get("open")
                        existing.high = row.get("high")
                        existing.low = row.get("low")
                        existing.close = row.get("close")
                        existing.volume = row.get("volume")
                        existing.pct_change = row.get("pct_change")
                        existing.updated_at = datetime.utcnow()
                        stats["updated"] += 1
                    else:
                        # Insert new record
                        record = MarketDataDaily(
                            symbol=symbol,
                            name=name,
                            node=node,
                            date=date,
                            open=row.get("open"),
                            high=row.get("high"),
                            low=row.get("low"),
                            close=row.get("close"),
                            volume=row.get("volume"),
                            pct_change=row.get("pct_change"),
                        )
                        self.db.add(record)
                        stats["inserted"] += 1
                        
                except Exception as e:
                    logger.error(f"Error saving {symbol} {row.get('date')}: {e}")
                    stats["errors"] += 1
        
        # Commit all changes
        self.db.commit()
        
        logger.info(
            f"Save complete: {stats['inserted']} inserted, "
            f"{stats['updated']} updated, {stats['errors']} errors"
        )
        
        return stats
    
    def collect_and_save(
        self,
        node: Optional[str] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        Main method: Fetch data and save to database.
        
        Args:
            node: Optional node filter (us, eu, asia, etc.)
            days: Number of days to fetch (default: 30)
        
        Returns:
            Summary of collection results
        """
        start_date = datetime.now() - timedelta(days=days)
        end_date = datetime.now()
        
        # Fetch data
        if node:
            data = self.fetch_node_data(node, start_date, end_date)
        else:
            data = self.fetch_all_data(start_date, end_date)
        
        # Save to database
        stats = self.save_to_database(data)
        
        return {
            "symbols_fetched": len(data),
            "date_range": {
                "start": start_date.strftime("%Y-%m-%d"),
                "end": end_date.strftime("%Y-%m-%d"),
            },
            "records": stats,
        }


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def get_latest_prices(db: Session, symbols: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    Get the latest price for each symbol.
    
    Args:
        db: Database session
        symbols: Optional list of symbols to filter
    
    Returns:
        List of latest prices per symbol
    """
    from sqlalchemy import func
    
    # Subquery to get max date per symbol
    subq = db.query(
        MarketDataDaily.symbol,
        func.max(MarketDataDaily.date).label("max_date"),
    ).group_by(MarketDataDaily.symbol).subquery()
    
    # Main query
    query = db.query(MarketDataDaily).join(
        subq,
        and_(
            MarketDataDaily.symbol == subq.c.symbol,
            MarketDataDaily.date == subq.c.max_date,
        ),
    )
    
    if symbols:
        query = query.filter(MarketDataDaily.symbol.in_(symbols))
    
    results = query.all()
    
    return [r.to_dict() for r in results]


def get_market_status(db: Session) -> Dict[str, Any]:
    """
    Get current status of all global markets.
    
    Returns:
        Dictionary with market status by node
    """
    latest = get_latest_prices(db)
    
    # Group by node
    by_node = {}
    for item in latest:
        node = item.get("node", "unknown")
        if node not in by_node:
            by_node[node] = []
        by_node[node].append(item)
    
    # Calculate node summaries
    status = {}
    for node, items in by_node.items():
        changes = [i["pct_change"] for i in items if i.get("pct_change") is not None]
        avg_change = sum(changes) / len(changes) if changes else 0
        
        status[node] = {
            "indices": items,
            "count": len(items),
            "avg_change": round(avg_change, 2),
            "status": "bullish" if avg_change > 0.1 else "bearish" if avg_change < -0.1 else "neutral",
        }
    
    return status
