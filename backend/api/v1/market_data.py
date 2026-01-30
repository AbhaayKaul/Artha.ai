"""
Market Data API Endpoints
Fetch, collect, and view global market data
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.dependencies import get_db
from db.models import MarketDataDaily, IndexConfig
from services.collector import MarketDataCollector, get_latest_prices, get_market_status

router = APIRouter(prefix="/market", tags=["Market Data"])


# ============================================================================
# DATA COLLECTION ENDPOINTS
# ============================================================================


@router.post(
    "/collect",
    summary="Collect market data from yfinance",
    response_description="Collection summary",
)
def collect_market_data(
    node: Optional[str] = Query(
        None,
        description="Filter by node (us, eu, asia, commodity, domestic, vix)",
    ),
    days: int = Query(
        30,
        ge=1,
        le=2000,
        description="Number of days to fetch (1-2000)",
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Trigger data collection from yfinance.
    
    This endpoint fetches OHLC data for all configured indices
    and stores them in the database.
    
    **Node Options:**
    - `us` - S&P 500, Nasdaq, Dow Jones, DXY, Treasury Yield
    - `domestic` - Nifty 50, Bank Nifty, India VIX
    - `eu` - DAX, FTSE, CAC 40
    - `asia` - Nikkei, KOSPI, Hang Seng, Shanghai
    - `commodity` - Gold, Silver, Crude, Copper
    - `vix` - CBOE VIX
    
    Leave `node` empty to collect all data.
    """
    collector = MarketDataCollector(db)
    
    try:
        result = collector.collect_and_save(node=node, days=days)
        return {
            "status": "success",
            "message": f"Data collection completed",
            **result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Collection failed: {str(e)}")


@router.post(
    "/collect/{symbol}",
    summary="Collect data for a specific symbol",
    response_description="Collection result for single symbol",
)
def collect_single_symbol(
    symbol: str,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Collect data for a specific symbol.
    
    **Example symbols:**
    - `^GSPC` - S&P 500
    - `^NSEI` - Nifty 50
    - `GC=F` - Gold Futures
    """
    collector = MarketDataCollector(db)
    
    start_date = datetime.now() - timedelta(days=days)
    end_date = datetime.now()
    
    df = collector.fetch_single_symbol(symbol, start_date, end_date)
    
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No data found for symbol: {symbol}")
    
    # Save to database
    stats = collector.save_to_database({symbol: df})
    
    return {
        "status": "success",
        "symbol": symbol,
        "rows_fetched": len(df),
        "records": stats,
    }


# =============================================================================
# MARKET STATUS ENDPOINTS
# =============================================================================


@router.get(
    "/status",
    summary="Get global market status",
    response_description="Current status of all markets by node",
)
def get_global_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get the current status of all global markets.
    
    Returns latest prices grouped by node with:
    - Individual index prices and changes
    - Average change per node
    - Bullish/Bearish/Neutral status
    """
    status = get_market_status(db)
    
    if not status:
        return {
            "message": "No market data available. Run /market/collect first.",
            "status": {},
        }
    
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "nodes": status,
    }


@router.get(
    "/latest",
    summary="Get latest prices for all indices",
    response_description="Latest price for each tracked index",
)
def get_latest_market_data(
    node: Optional[str] = Query(None, description="Filter by node"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get the most recent price data for all tracked indices.
    """
    # Get symbols for the node if specified
    symbols = None
    if node:
        configs = db.query(IndexConfig).filter(
            IndexConfig.node == node,
            IndexConfig.is_active == True,
        ).all()
        symbols = [c.symbol for c in configs]
    
    latest = get_latest_prices(db, symbols)
    
    return {
        "count": len(latest),
        "data": latest,
    }


@router.get(
    "/history/{symbol}",
    summary="Get historical data for a symbol",
    response_description="Historical OHLC data",
)
def get_symbol_history(
    symbol: str,
    days: int = Query(30, ge=1, le=365, description="Number of days"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get historical OHLC data for a specific symbol.
    
    **Example:**
    `/market/history/^GSPC?days=30`
    """
    start_date = datetime.now() - timedelta(days=days)
    
    records = db.query(MarketDataDaily).filter(
        MarketDataDaily.symbol == symbol,
        MarketDataDaily.date >= start_date.date(),
    ).order_by(MarketDataDaily.date.desc()).all()
    
    if not records:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for {symbol}. Try running /market/collect first.",
        )
    
    return {
        "symbol": symbol,
        "name": records[0].name if records else symbol,
        "count": len(records),
        "data": [r.to_dict() for r in records],
    }


# =============================================================================
# CONFIGURATION ENDPOINTS
# =============================================================================


@router.get(
    "/indices",
    summary="List all tracked indices",
    response_description="Configuration of tracked indices",
)
def list_tracked_indices(
    node: Optional[str] = Query(None, description="Filter by node"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    List all indices configured for tracking.
    """
    query = db.query(IndexConfig).filter(IndexConfig.is_active == True)
    
    if node:
        query = query.filter(IndexConfig.node == node)
    
    configs = query.order_by(IndexConfig.node, IndexConfig.symbol).all()
    
    # Group by node
    by_node = {}
    for c in configs:
        if c.node not in by_node:
            by_node[c.node] = []
        by_node[c.node].append({
            "symbol": c.symbol,
            "name": c.name,
            "weight": c.weight,
        })
    
    return {
        "total": len(configs),
        "nodes": by_node,
    }


@router.get(
    "/nodes",
    summary="Get node weights",
    response_description="Weight distribution across nodes",
)
def get_node_weights() -> Dict[str, Any]:
    """
    Get the weight distribution for each node in the prediction model.
    """
    from services.collector import NODE_WEIGHTS
    
    return {
        "description": "Weight distribution for Nifty 50 prediction",
        "total_weight": sum(NODE_WEIGHTS.values()),
        "nodes": NODE_WEIGHTS,
    }
