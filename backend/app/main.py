"""
Artha.ai - Global Market Predictive Engine
FastAPI Application Entry Point
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info(f"🚀 Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"📍 Environment: {settings.environment}")
    logger.info(f"🔧 Debug mode: {settings.debug}")
    logger.info(f"🗄️  Database: {settings.database_url}")
    
    # Initialize database tables
    from db.database import create_all_tables
    create_all_tables()
    logger.info("✅ Database initialized")
    
    # Seed default index configurations
    await seed_index_config()
    
    # TODO: Initialize Redis connection (if enabled)
    # TODO: Load ML models
    
    yield
    
    # Shutdown
    logger.info(f"👋 Shutting down {settings.app_name}")


async def seed_index_config():
    """
    Seed the database with default index configurations.
    Only inserts if the table is empty.
    """
    from db.database import get_db_context
    from db.models import IndexConfig
    
    # Default indices to track
    default_indices = [
        # US Node (35% weight)
        {"symbol": "^GSPC", "name": "S&P 500", "node": "us", "weight": 0.30},
        {"symbol": "^NDX", "name": "Nasdaq 100", "node": "us", "weight": 0.30},
        {"symbol": "^DJI", "name": "Dow Jones", "node": "us", "weight": 0.15},
        {"symbol": "DX-Y.NYB", "name": "US Dollar Index", "node": "us", "weight": 0.15},
        {"symbol": "^TNX", "name": "10Y Treasury Yield", "node": "us", "weight": 0.10},
        
        # Domestic Node (20% weight)
        {"symbol": "^NSEI", "name": "Nifty 50", "node": "domestic", "weight": 0.40},
        {"symbol": "^NSEBANK", "name": "Bank Nifty", "node": "domestic", "weight": 0.30},
        {"symbol": "^INDIAVIX", "name": "India VIX", "node": "domestic", "weight": 0.30},
        
        # EU Node (12% weight)
        {"symbol": "^GDAXI", "name": "DAX (Germany)", "node": "eu", "weight": 0.40},
        {"symbol": "^FTSE", "name": "FTSE 100 (UK)", "node": "eu", "weight": 0.35},
        {"symbol": "^FCHI", "name": "CAC 40 (France)", "node": "eu", "weight": 0.25},
        
        # Asia Node (10% weight)
        {"symbol": "^N225", "name": "Nikkei 225 (Japan)", "node": "asia", "weight": 0.40},
        {"symbol": "^KS11", "name": "KOSPI (Korea)", "node": "asia", "weight": 0.25},
        {"symbol": "^HSI", "name": "Hang Seng (HK)", "node": "asia", "weight": 0.20},
        {"symbol": "000001.SS", "name": "Shanghai Composite", "node": "asia", "weight": 0.15},
        
        # Commodity Node (10% weight)
        {"symbol": "GC=F", "name": "Gold Futures", "node": "commodity", "weight": 0.35},
        {"symbol": "SI=F", "name": "Silver Futures", "node": "commodity", "weight": 0.15},
        {"symbol": "BZ=F", "name": "Brent Crude", "node": "commodity", "weight": 0.40},
        {"symbol": "HG=F", "name": "Copper Futures", "node": "commodity", "weight": 0.10},
        
        # VIX Node (8% weight)
        {"symbol": "^VIX", "name": "CBOE VIX", "node": "vix", "weight": 0.60},
    ]
    
    with get_db_context() as db:
        # Check if already seeded
        existing = db.query(IndexConfig).first()
        if existing:
            logger.info("📊 Index config already seeded, skipping...")
            return
        
        # Insert default indices
        for idx_data in default_indices:
            idx = IndexConfig(**idx_data)
            db.add(idx)
        
        db.commit()
        logger.info(f"📊 Seeded {len(default_indices)} index configurations")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="""
    🌍 **Global Market Predictive Engine for Indian Markets**
    
    Predicts daily trends for Nifty 50 and Indian Precious Metals by analyzing:
    - US Markets (S&P 500, Nasdaq, DXY)
    - Asian Markets (Nikkei, KOSPI, Hang Seng)
    - European Markets (DAX, FTSE)
    - Commodities (Gold, Silver, Crude)
    - VIX/Fear Indicators
    - Geopolitical Sentiment (NLP)
    
    ---
    
    **⚠️ Disclaimer:** This system provides predictions, not financial advice.
    Past performance does not guarantee future results.
    """,
    version=settings.app_version,
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
    openapi_url="/openapi.json" if settings.is_development else None,
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# HEALTH CHECK ENDPOINTS
# =============================================================================


@app.get(
    "/",
    tags=["Root"],
    summary="Root endpoint",
    response_description="Welcome message",
)
async def root() -> Dict[str, Any]:
    """
    Root endpoint returning basic API information.
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Global Market Predictive Engine for Indian Markets",
        "docs": "/docs" if settings.is_development else "Disabled in production",
        "health": "/health",
    }


@app.get(
    "/health",
    tags=["Health"],
    summary="Health check endpoint",
    response_description="Health status of the application",
)
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint for load balancers and monitoring.
    
    Returns:
        Health status including:
        - Application status
        - Environment
        - Timestamp
        - Service dependencies status
    """
    from db.database import get_db_context
    from db.models import IndexConfig
    
    # Check database connectivity
    db_status = "unhealthy"
    db_info = {}
    try:
        with get_db_context() as db:
            # Quick query to test connection
            count = db.query(IndexConfig).count()
            db_status = "healthy"
            db_info = {"indices_configured": count}
    except Exception as e:
        db_info = {"error": str(e)}
    
    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "environment": settings.environment,
        "version": settings.app_version,
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "database": {
                "status": db_status,
                **db_info,
            },
            "redis": {
                "status": "disabled" if not settings.redis_enabled else "not_connected",
            },
            "ml_model": {
                "status": "not_loaded",  # TODO: Implement
            },
        },
    }


@app.get(
    "/health/ready",
    tags=["Health"],
    summary="Readiness probe",
    response_description="Readiness status",
)
async def readiness_check() -> Dict[str, Any]:
    """
    Kubernetes readiness probe endpoint.
    Returns 200 only when the application is ready to serve traffic.
    """
    # TODO: Check if all dependencies are ready
    is_ready = True  # Placeholder
    
    if not is_ready:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "reason": "Dependencies not available"},
        )
    
    return {"status": "ready", "timestamp": datetime.utcnow().isoformat()}


@app.get(
    "/health/live",
    tags=["Health"],
    summary="Liveness probe",
    response_description="Liveness status",
)
async def liveness_check() -> Dict[str, Any]:
    """
    Kubernetes liveness probe endpoint.
    Returns 200 as long as the application is running.
    """
    return {"status": "alive", "timestamp": datetime.utcnow().isoformat()}


# =============================================================================
# API ROUTES
# =============================================================================

# Import and include API routers
from api.v1.market_data import router as market_data_router
from api.v1.features import router as features_router
from api.v1.ml import router as ml_router
app.include_router(market_data_router, prefix="/api/v1")
app.include_router(features_router, prefix="/api/v1")
app.include_router(ml_router, prefix="/api/v1")

# TODO: Add more routers as they're built
# from api.v1.predictions import router as predictions_router
# app.include_router(predictions_router, prefix="/api/v1")


# =============================================================================
# EXCEPTION HANDLERS
# =============================================================================


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler for unhandled exceptions.
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.debug else "An unexpected error occurred",
            "path": str(request.url),
        },
    )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        workers=settings.workers if settings.is_production else 1,
    )
