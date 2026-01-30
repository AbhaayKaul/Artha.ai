"""
Pytest Configuration and Fixtures
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    """
    Create a test client for the FastAPI application.
    """
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def api_prefix():
    """
    API version prefix for endpoints.
    """
    return "/api/v1"


@pytest.fixture
def sample_market_data():
    """
    Sample market data for testing.
    """
    return {
        "symbol": "^GSPC",
        "date": "2025-01-30",
        "open": 6050.25,
        "high": 6075.50,
        "low": 6025.00,
        "close": 6060.75,
        "volume": 3500000000,
        "pct_change": 0.85,
    }


@pytest.fixture
def sample_prediction():
    """
    Sample prediction response for testing.
    """
    return {
        "trend": "BULLISH",
        "probability": 72.5,
        "confidence_interval": {"low": 65.0, "high": 79.0},
        "expected_range": {"low": 24150, "high": 24380},
        "regime": "BULL",
        "model_version": "v1.0.0",
    }
