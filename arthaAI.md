# Global Market Predictive Engine (Indian Markets)
## High-Level Design Document v2.0

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Overview](#2-system-overview)
3. [Technical Stack](#3-technical-stack)
4. [Data Ingestion Architecture](#4-data-ingestion-architecture)
5. [Service Architecture](#5-service-architecture)
6. [Machine Learning Pipeline](#6-machine-learning-pipeline)
7. [Frontend Dashboard](#7-frontend-dashboard)
8. [Database Schema](#8-database-schema)
9. [API Specification](#9-api-specification)
10. [Deployment Architecture](#10-deployment-architecture)
11. [Implementation Roadmap](#11-implementation-roadmap)
12. [Risk & Compliance](#12-risk--compliance)

---

## 1. Executive Summary

### 1.1 Purpose

A web-based intelligent dashboard that uses Machine Learning to predict the daily trend of:
- **Nifty 50** (India's benchmark stock index)
- **Indian Precious Metals** (Gold/Silver MCX prices)

### 1.2 Core Value Proposition

By the time Indian markets open at **9:15 AM IST**, global markets have already provided significant signals:
- US markets closed at 7:00 AM IST (previous night)
- Asian markets (Japan, Korea) have traded for hours
- European markets are about to open

This system captures these **"global cues"** and synthesizes them into an actionable prediction with confidence intervals.

### 1.3 Key Differentiators

| Feature | Description |
|---------|-------------|
| **Multi-Node Weighted Architecture** | 8 distinct data nodes with empirically-derived weights |
| **Regime-Aware ML** | Different models for Bull/Bear/Sideways markets |
| **Real-Time SGX Nifty Integration** | The actual pre-market indicator, not just historical data |
| **NLP Sentiment Analysis** | FinBERT-powered geopolitical risk scoring |
| **Confidence Intervals** | Not just predictions, but uncertainty bounds |
| **What-If Simulator** | Interactive scenario testing for users |

---

## 2. System Overview

### 2.1 High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              DATA SOURCES                                     │
├──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬───────────┤
│ yfinance │ NewsAPI  │ NSE Data │SGX Nifty │ VIX APIs │ Treasury │ FII/DII   │
└────┬─────┴────┬─────┴────┬─────┴────┬─────┴────┬─────┴────┬─────┴─────┬─────┘
     │          │          │          │          │          │           │
     └──────────┴──────────┴────┬─────┴──────────┴──────────┴───────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         COLLECTOR SERVICE                                     │
│  • Circuit breaker for API resilience                                        │
│  • Fallback to Redis cache on failure                                        │
│  • Cron-scheduled + real-time triggers                                       │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         REDIS STREAMS                                         │
│                    (Async Message Queue)                                      │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         PROCESSOR SERVICE                                     │
│  • Timezone normalization (US T-1 → India T-0)                               │
│  • FinBERT NLP sentiment scoring                                             │
│  • Technical indicators (RSI, MACD, Bollinger)                               │
│  • Lag features (1, 2, 3, 5-day returns)                                     │
│  • Calendar features (expiry, budget, Fed meetings)                          │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         REGIME DETECTOR                                       │
│                    (Bull / Bear / Sideways)                                   │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         ML INFERENCE SERVICE                                  │
│  • Regime-specific model selection                                           │
│  • XGBoost ensemble prediction                                               │
│  • Confidence interval calculation                                           │
│  • Expected range prediction                                                 │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │                               │
                ▼                               ▼
┌───────────────────────┐           ┌───────────────────────┐
│      PostgreSQL       │           │    ALERT SERVICE      │
│   (Persist Results)   │           │ (Telegram/Email/SMS)  │
└───────────────────────┘           └───────────────────────┘
                │                               │
                └───────────────┬───────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                         NEXT.JS FRONTEND                                      │
│  • Global Heatmap          • Prediction Dial                                 │
│  • Correlated Pairs        • What-If Simulator                               │
│  • Historical Accuracy     • Alert Configuration                             │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow Timeline

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DAILY DATA FLOW TIMELINE (IST)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  4:00 AM   US Market closes → Collect S&P 500, Nasdaq, DXY final data      │
│            │                                                                │
│  5:30 AM   Asian markets active → Collect Nikkei, KOSPI real-time          │
│            │                                                                │
│  6:00 AM   News aggregation → Run FinBERT sentiment analysis               │
│            │                                                                │
│  7:00 AM   SGX Nifty active → Collect pre-market indicator                 │
│            │                                                                │
│  8:00 AM   Feature engineering complete → ML inference triggered           │
│            │                                                                │
│  8:30 AM   ★ PREDICTION READY → Push alerts to subscribers                 │
│            │                                                                │
│  9:15 AM   Indian market opens → Begin tracking actual vs predicted        │
│            │                                                                │
│  1:30 PM   EU markets active → Mid-day volatility update                   │
│            │                                                                │
│  3:30 PM   Indian market closes → Calculate prediction accuracy            │
│            │                                                                │
│  6:30 PM   EU markets close → Collect final EU data                        │
│            │                                                                │
│ 11:30 PM   US pre-market opens → Begin next cycle                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Technical Stack

### 3.1 Core Technologies

| Layer | Technology | Justification |
|-------|------------|---------------|
| **Frontend** | Next.js 14 (App Router) | Server components, streaming, optimal DX |
| **UI Components** | Shadcn/UI + Tailwind CSS | Accessible, customizable, modern aesthetics |
| **Charts** | Recharts + D3.js | Recharts for standard charts, D3 for heatmap |
| **Backend** | FastAPI (Python 3.11+) | Async support, automatic OpenAPI docs, ML ecosystem |
| **Task Queue** | Celery + Redis | Distributed task processing, scheduling |
| **Database** | PostgreSQL 15 | ACID compliance, time-series extensions |
| **Cache** | Redis 7 | Real-time price caching, pub/sub for updates |
| **ML Framework** | XGBoost, Scikit-learn | Tabular data excellence, interpretability |
| **NLP** | Transformers (FinBERT) | Finance-specific sentiment analysis |
| **Containerization** | Docker + Docker Compose | Consistent environments, easy deployment |

### 3.2 External Data Sources

| Source | Data Type | Update Frequency | Fallback |
|--------|-----------|------------------|----------|
| **yfinance** | OHLC prices, indices | Real-time/EOD | Alpha Vantage |
| **NewsAPI / GNews** | News headlines | Every 15 min | Google News RSS |
| **NSE India** | FII/DII flows, Nifty data | Daily EOD | MoneyControl scrape |
| **Investing.com** | SGX Nifty | Real-time | TradingView widget |
| **CBOE** | VIX data | Real-time | yfinance `^VIX` |

### 3.3 Python Dependencies

```txt
# Core Framework
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
celery>=5.3.0
redis>=5.0.0

# Data Processing
pandas>=2.2.0
numpy>=1.26.0
yfinance>=0.2.36
requests>=2.31.0
httpx>=0.26.0

# Machine Learning
scikit-learn>=1.4.0
xgboost>=2.0.0
transformers>=4.37.0
torch>=2.2.0

# Technical Analysis
ta>=0.11.0
pandas-ta>=0.3.14b

# Database
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.9
alembic>=1.13.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.6.0
pydantic-settings>=2.1.0
tenacity>=8.2.0
circuitbreaker>=2.0.0
pytz>=2024.1
```

---

## 4. Data Ingestion Architecture

### 4.1 Node Definitions & Weights

The prediction engine uses a **weighted multi-node architecture** where each global market contributes to the final prediction based on empirical correlation analysis.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           NODE WEIGHT DISTRIBUTION                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   US NODE ████████████████████████████████████░░░░░░░░░░░░░  35%           │
│                                                                             │
│   DOMESTIC ████████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░  20%           │
│                                                                             │
│   EU NODE ████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  12%           │
│                                                                             │
│   ASIA NODE ██████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  10%           │
│                                                                             │
│   COMMODITY ██████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  10%           │
│                                                                             │
│   VIX/FEAR ████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   8%           │
│                                                                             │
│   GEOPOLITICS █████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   5%           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Detailed Node Specifications

#### Node 1: US Node (35% Weight)

**Rationale:** US markets are the primary trend-setter. Nasdaq directly impacts Indian IT stocks (Infosys, TCS, Wipro). S&P 500 sets global risk sentiment.

| Instrument | Symbol | Data Points | Correlation to Nifty |
|------------|--------|-------------|---------------------|
| S&P 500 | `^GSPC` | OHLC, % Change | +0.72 |
| Nasdaq 100 | `^NDX` | OHLC, % Change | +0.68 |
| Dow Jones | `^DJI` | OHLC, % Change | +0.65 |
| Dollar Index (DXY) | `DX-Y.NYB` | Close, % Change | -0.45 |
| S&P 500 Futures | `ES=F` | Real-time price | +0.75 |
| Nasdaq Futures | `NQ=F` | Real-time price | +0.70 |
| 10Y Treasury Yield | `^TNX` | Yield, Change | -0.35 |

**Features Extracted:**
- `us_sp500_return`: Daily percentage return
- `us_nasdaq_return`: Daily percentage return
- `us_dxy_return`: Dollar strength indicator
- `us_futures_gap`: Futures vs previous close gap
- `us_yield_change`: Treasury yield movement

---

#### Node 2: Domestic Node (20% Weight)

**Rationale:** Local institutional buying (DII) can cushion global sell-offs. FII flows predict foreign sentiment.

| Instrument | Symbol/Source | Data Points |
|------------|---------------|-------------|
| Nifty 50 | `^NSEI` | OHLC, Historical returns |
| Bank Nifty | `^NSEBANK` | OHLC, Sector strength |
| SGX Nifty | Investing.com | Pre-market indicator |
| FII Net Flow | NSE India | Daily buy/sell (₹ Cr) |
| DII Net Flow | NSE India | Daily buy/sell (₹ Cr) |
| India VIX | `^INDIAVIX` | Volatility expectation |

**Features Extracted:**
- `nifty_prev_return`: Previous day's return
- `nifty_5d_momentum`: 5-day rolling return
- `nifty_20d_momentum`: 20-day rolling return
- `fii_flow_normalized`: FII flow / Average volume
- `dii_flow_normalized`: DII flow / Average volume
- `sgx_nifty_gap`: SGX Nifty vs Nifty previous close
- `india_vix_level`: Current India VIX value
- `india_vix_change`: Change in India VIX

---

#### Node 3: EU Node (12% Weight)

**Rationale:** European markets affect mid-day (1:30 PM IST) volatility when London and Frankfurt are active.

| Instrument | Symbol | Data Points |
|------------|--------|-------------|
| DAX (Germany) | `^GDAXI` | OHLC, % Change |
| FTSE 100 (UK) | `^FTSE` | OHLC, % Change |
| CAC 40 (France) | `^FCHI` | OHLC, % Change |
| Euro Stoxx 50 | `^STOXX50E` | OHLC, % Change |

**Features Extracted:**
- `eu_dax_return`: DAX daily return
- `eu_ftse_return`: FTSE daily return
- `eu_composite_return`: Weighted average of EU indices

---

#### Node 4: Asia Node (10% Weight)

**Rationale:** Asian markets (Japan, Korea) trade before India and predict the **opening gap** at 9:15 AM IST.

| Instrument | Symbol | Data Points |
|------------|--------|-------------|
| Nikkei 225 (Japan) | `^N225` | OHLC, % Change |
| KOSPI (Korea) | `^KS11` | OHLC, % Change |
| Hang Seng (HK) | `^HSI` | OHLC, % Change |
| Shanghai Composite | `000001.SS` | OHLC, % Change |

**Features Extracted:**
- `asia_nikkei_return`: Nikkei daily return
- `asia_kospi_return`: KOSPI daily return
- `asia_hsi_return`: Hang Seng daily return
- `asia_composite_return`: Weighted average

---

#### Node 5: Commodity Node (10% Weight)

**Rationale:** Gold serves as a safe-haven indicator. Crude oil impacts inflation expectations and input costs for Indian companies.

| Instrument | Symbol | Data Points |
|------------|--------|-------------|
| Gold Spot | `GC=F` | OHLC, % Change |
| Silver Spot | `SI=F` | OHLC, % Change |
| Brent Crude | `BZ=F` | OHLC, % Change |
| WTI Crude | `CL=F` | OHLC, % Change |
| Copper | `HG=F` | OHLC (economic indicator) |

**Features Extracted:**
- `gold_return`: Gold daily return
- `silver_return`: Silver daily return
- `crude_return`: Brent crude daily return
- `gold_silver_ratio`: Gold/Silver ratio (risk indicator)
- `crude_gold_ratio`: Crude/Gold ratio

---

#### Node 6: VIX/Fear Node (8% Weight) — NEW

**Rationale:** VIX (fear gauge) is critical for predicting volatility regimes. High VIX = high uncertainty = potential for large moves.

| Instrument | Symbol | Data Points |
|------------|--------|-------------|
| CBOE VIX | `^VIX` | Level, Change, Percentile |
| India VIX | `^INDIAVIX` | Level, Change |

**Features Extracted:**
- `vix_level`: Current US VIX value
- `vix_percentile`: VIX percentile (vs 1-year history)
- `vix_change`: Daily VIX change
- `vix_term_structure`: VIX vs VIX3M (contango/backwardation)
- `india_vix_premium`: India VIX - US VIX spread

---

#### Node 7: Geopolitics Node (5% Weight)

**Rationale:** Geopolitical events act as a **volatility multiplier**. Wars, trade tensions, and policy changes can override technical signals.

| Source | Keywords Tracked |
|--------|------------------|
| NewsAPI / GNews | "India economy", "RBI", "Fed rate", "China trade" |
| Reuters | "Middle East", "Oil supply", "Sanctions" |
| Bloomberg (headlines) | "Market crash", "Rally", "Recession" |

**NLP Processing:**
- Model: **FinBERT** (finance-specific BERT)
- Output: Sentiment score (-1 to +1)
- Aggregation: Weighted average of last 24h headlines

**Features Extracted:**
- `sentiment_score`: Average sentiment (-1 to +1)
- `sentiment_volatility`: Std dev of sentiment scores
- `negative_headline_count`: Count of strongly negative headlines
- `geopolitical_risk_index`: Composite risk score

---

### 4.3 Node Weight Configuration

Weights are externalized for easy tuning:

```yaml
# config/node_weights.yaml

version: "2.0"
last_updated: "2025-01-15"
calibration_period: "2020-01-01 to 2024-12-31"

nodes:
  us_node:
    weight: 0.35
    components:
      sp500: 0.30
      nasdaq: 0.30
      dxy: 0.15
      futures: 0.15
      treasury: 0.10
    
  domestic_node:
    weight: 0.20
    components:
      nifty_momentum: 0.25
      sgx_nifty: 0.35
      fii_flow: 0.20
      dii_flow: 0.10
      india_vix: 0.10
    
  eu_node:
    weight: 0.12
    components:
      dax: 0.40
      ftse: 0.35
      stoxx50: 0.25
    
  asia_node:
    weight: 0.10
    components:
      nikkei: 0.40
      kospi: 0.25
      hang_seng: 0.20
      shanghai: 0.15
    
  commodity_node:
    weight: 0.10
    components:
      gold: 0.35
      silver: 0.15
      crude: 0.40
      copper: 0.10
    
  vix_node:
    weight: 0.08
    components:
      us_vix: 0.60
      india_vix: 0.40
    
  geopolitics_node:
    weight: 0.05
    sentiment_decay_hours: 24
    high_impact_keywords:
      - "war"
      - "sanctions"
      - "rate hike"
      - "recession"
```

---

## 5. Service Architecture

### 5.1 Directory Structure

```
/backend
├── /app
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entry
│   ├── config.py                  # Settings and configuration
│   └── dependencies.py            # Dependency injection
│
├── /services
│   ├── __init__.py
│   ├── collector.py               # Data ingestion service
│   ├── processor.py               # Feature engineering service
│   ├── model.py                   # ML inference service
│   ├── regime_detector.py         # Market regime classification
│   ├── backtester.py              # Historical validation service
│   ├── alerter.py                 # Notification service
│   └── resilience.py              # Circuit breakers & fallbacks
│
├── /models
│   ├── __init__.py
│   ├── registry.json              # Model version tracking
│   ├── base_model.py              # Abstract model interface
│   ├── xgboost_model.py           # XGBoost implementation
│   ├── ensemble_model.py          # Ensemble orchestration
│   └── /artifacts                 # Trained model files
│       ├── bull_regime_v1.pkl
│       ├── bear_regime_v1.pkl
│       └── sideways_regime_v1.pkl
│
├── /schemas
│   ├── __init__.py
│   ├── prediction.py              # Prediction request/response
│   ├── market_data.py             # Market data schemas
│   └── alerts.py                  # Alert configuration schemas
│
├── /api
│   ├── __init__.py
│   ├── v1/
│   │   ├── __init__.py
│   │   ├── predictions.py         # Prediction endpoints
│   │   ├── market_data.py         # Market data endpoints
│   │   ├── backtests.py           # Backtest endpoints
│   │   └── alerts.py              # Alert endpoints
│   └── websocket.py               # Real-time updates
│
├── /db
│   ├── __init__.py
│   ├── database.py                # Database connection
│   ├── models.py                  # SQLAlchemy models
│   └── /migrations                # Alembic migrations
│
├── /tasks
│   ├── __init__.py
│   ├── celery_app.py              # Celery configuration
│   ├── scheduled_tasks.py         # Cron jobs
│   └── async_tasks.py             # Async processing tasks
│
├── /utils
│   ├── __init__.py
│   ├── timezone.py                # Timezone utilities
│   ├── technical_indicators.py    # TA calculations
│   └── validators.py              # Data validators
│
├── /tests
│   ├── __init__.py
│   ├── test_collector.py
│   ├── test_processor.py
│   ├── test_model.py
│   └── conftest.py                # Pytest fixtures
│
├── /config
│   ├── node_weights.yaml          # Node weight configuration
│   ├── model_config.yaml          # Model hyperparameters
│   └── alert_templates.yaml       # Alert message templates
│
├── requirements.txt
├── Dockerfile
└── docker-compose.yml

/frontend
├── /app
│   ├── layout.tsx                 # Root layout
│   ├── page.tsx                   # Landing page
│   ├── /dashboard
│   │   ├── page.tsx               # Main dashboard
│   │   └── loading.tsx            # Loading state
│   ├── /heatmap
│   │   └── page.tsx               # Global heatmap view
│   ├── /prediction
│   │   └── page.tsx               # Prediction dial view
│   ├── /correlations
│   │   └── page.tsx               # Correlated pairs view
│   ├── /simulator
│   │   └── page.tsx               # What-if simulator
│   ├── /history
│   │   └── page.tsx               # Prediction history
│   └── /settings
│       └── page.tsx               # Alert settings
│
├── /components
│   ├── /ui                        # Shadcn components
│   ├── /charts
│   │   ├── GlobalHeatmap.tsx
│   │   ├── PredictionDial.tsx
│   │   ├── CorrelationScatter.tsx
│   │   └── AccuracyChart.tsx
│   ├── /dashboard
│   │   ├── NodeCard.tsx
│   │   ├── PredictionSummary.tsx
│   │   └── MarketStatus.tsx
│   └── /simulator
│       └── ScenarioForm.tsx
│
├── /lib
│   ├── api.ts                     # API client
│   ├── utils.ts                   # Utilities
│   └── constants.ts               # Constants
│
├── /hooks
│   ├── usePrediction.ts
│   ├── useMarketData.ts
│   └── useWebSocket.ts
│
├── /types
│   └── index.ts                   # TypeScript types
│
├── tailwind.config.ts
├── next.config.js
└── package.json
```

---

### 5.2 Service Specifications

#### A. Collector Service (`/services/collector.py`)

**Responsibilities:**
1. Fetch OHLC data from yfinance for all global indices
2. Collect SGX Nifty pre-market data
3. Fetch FII/DII flow data from NSE
4. Scrape news headlines for sentiment analysis
5. Handle API failures with circuit breakers

**Scheduling:**

| Task | Schedule | Description |
|------|----------|-------------|
| `collect_us_data` | 4:00 AM IST | US market close data |
| `collect_asia_data` | 6:00 AM IST (hourly) | Real-time Asian data |
| `collect_sgx_nifty` | 7:00 AM - 9:15 AM (every 5 min) | Pre-market indicator |
| `collect_news` | Every 15 minutes | News headlines |
| `collect_fii_dii` | 6:00 PM IST | Daily institutional flows |

**Circuit Breaker Configuration:**

```python
CIRCUIT_CONFIG = {
    "failure_threshold": 3,      # Failures before opening circuit
    "recovery_timeout": 60,      # Seconds before retry
    "expected_exceptions": [
        ConnectionError,
        TimeoutError,
        HTTPException
    ]
}
```

---

#### B. Processor Service (`/services/processor.py`)

**Responsibilities:**
1. Normalize timestamps across timezones
2. Calculate technical indicators (RSI, MACD, Bollinger Bands)
3. Generate lag features (1, 2, 3, 5-day returns)
4. Add calendar features (expiry week, budget month, Fed proximity)
5. Run FinBERT sentiment analysis on news
6. Aggregate node scores

**Timezone Handling:**

```
US Data (T-1) ──────────────────────────────────────────────────────────────────
                    │
                    │ Align to India T-0
                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Example: Predicting Nifty for January 15, 2025 (India)                     │
│                                                                             │
│  US Data Used:     January 14, 2025 close (labeled as T-1)                  │
│  Asia Data Used:   January 15, 2025 morning (real-time)                     │
│  EU Data Used:     January 14, 2025 close (T-1)                             │
│  SGX Nifty:        January 15, 2025 pre-market (real-time)                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Feature List:**

```python
FEATURE_COLUMNS = [
    # US Node Features
    "us_sp500_return", "us_nasdaq_return", "us_dxy_return",
    "us_futures_gap", "us_yield_change",
    
    # Domestic Node Features
    "nifty_prev_return", "nifty_5d_momentum", "nifty_20d_momentum",
    "fii_flow_normalized", "dii_flow_normalized", "sgx_nifty_gap",
    "india_vix_level", "india_vix_change",
    
    # EU Node Features
    "eu_dax_return", "eu_ftse_return", "eu_composite_return",
    
    # Asia Node Features
    "asia_nikkei_return", "asia_kospi_return", "asia_composite_return",
    
    # Commodity Node Features
    "gold_return", "silver_return", "crude_return",
    "gold_silver_ratio", "crude_gold_ratio",
    
    # VIX Node Features
    "vix_level", "vix_percentile", "vix_change", "india_vix_premium",
    
    # Geopolitics Features
    "sentiment_score", "sentiment_volatility", "geopolitical_risk_index",
    
    # Technical Indicators
    "nifty_rsi_14", "nifty_macd_signal", "nifty_bb_position",
    "sp500_rsi_14", "sp500_macd_signal",
    
    # Lag Features
    "nifty_return_lag_1", "nifty_return_lag_2", "nifty_return_lag_3",
    "sp500_return_lag_1", "sp500_return_lag_2",
    
    # Calendar Features
    "day_of_week", "is_expiry_week", "is_budget_month",
    "days_to_fed_meeting", "is_quarter_end"
]
```

---

#### C. Regime Detector Service (`/services/regime_detector.py`)

**Responsibilities:**
1. Classify current market regime (Bull / Bear / Sideways)
2. Select appropriate model based on regime
3. Adjust confidence based on regime stability

**Regime Definitions:**

```python
REGIME_RULES = {
    "BULL": {
        "nifty_20d_return": "> 3%",
        "nifty_above_50_sma": True,
        "india_vix": "< 18"
    },
    "BEAR": {
        "nifty_20d_return": "< -3%",
        "nifty_below_50_sma": True,
        "india_vix": "> 22"
    },
    "SIDEWAYS": {
        "nifty_20d_return": "between -3% and 3%",
        "atr_percentile": "< 30"  # Low volatility
    }
}
```

**Regime-Specific Model Selection:**

```
                    ┌──────────────────┐
                    │ Regime Detector  │
                    │                  │
                    │  Input: Features │
                    │  Output: Regime  │
                    └────────┬─────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
         ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   BULL MODEL    │ │   BEAR MODEL    │ │ SIDEWAYS MODEL  │
│                 │ │                 │ │                 │
│  Optimized for  │ │  Optimized for  │ │  Optimized for  │
│  momentum &     │ │  downside risk  │ │  mean reversion │
│  breakouts      │ │  & hedging      │ │  & range-bound  │
└─────────────────┘ └─────────────────┘ └─────────────────┘
```

---

#### D. ML Inference Service (`/services/model.py`)

**Responsibilities:**
1. Load appropriate model based on regime
2. Generate prediction with confidence interval
3. Calculate expected price range
4. Log prediction for tracking

**Model Architecture:**

```python
class EnsemblePredictor:
    """
    Ensemble of regime-specific XGBoost models
    """
    
    def __init__(self):
        self.models = {
            "BULL": load_model("bull_regime_v1.pkl"),
            "BEAR": load_model("bear_regime_v1.pkl"),
            "SIDEWAYS": load_model("sideways_regime_v1.pkl")
        }
        self.regime_detector = RegimeDetector()
    
    def predict(self, features: pd.DataFrame) -> PredictionResult:
        # 1. Detect regime
        regime = self.regime_detector.detect(features)
        
        # 2. Select model
        model = self.models[regime]
        
        # 3. Generate prediction
        trend_probability = model.predict_proba(features)
        
        # 4. Calculate confidence interval (bootstrap)
        ci_low, ci_high = self._bootstrap_ci(model, features)
        
        # 5. Calculate expected range
        expected_range = self._calculate_range(features, trend_probability)
        
        return PredictionResult(
            trend="BULLISH" if trend_probability > 0.55 else "BEARISH" if trend_probability < 0.45 else "NEUTRAL",
            probability=round(trend_probability * 100, 1),
            confidence_interval=(ci_low, ci_high),
            expected_range=expected_range,
            regime=regime,
            model_version=model.version,
            features_used=len(features.columns)
        )
```

**Output Schema:**

```python
class PredictionResult(BaseModel):
    trend: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    probability: float                    # 0-100
    confidence_interval: Tuple[float, float]  # 95% CI
    expected_range: Dict[str, float]      # {"low": 24150, "high": 24380}
    regime: Literal["BULL", "BEAR", "SIDEWAYS"]
    model_version: str
    generated_at: datetime
    features_used: int
    disclaimer: str
```

---

#### E. Backtester Service (`/services/backtester.py`)

**Responsibilities:**
1. Run walk-forward validation on historical data
2. Calculate accuracy metrics (hit rate, Sharpe, max drawdown)
3. Generate performance reports
4. Compare model versions

**Backtest Methodology:**

```
Walk-Forward Validation
────────────────────────────────────────────────────────────────────────────────

Training Window: 252 days (1 year)
Test Window: 1 day
Step: 1 day

  ┌─────────────────────────────────────────┐
  │          Training Data                  │ Day T
  └─────────────────────────────────────────┘
                                             │
                                             ▼ Predict
                                            ┌───┐
                                            │ T │ Test
                                            └───┘
                                             │
                                             ▼ Compare
                                            Actual vs Predicted
                                             │
  ┌───────────────────────────────────────────┐
  │          Training Data                    │ Day T+1
  └───────────────────────────────────────────┘
                                               │
                                               ▼ Predict
                                              ┌───┐
                                              │T+1│ Test
                                              └───┘
```

**Metrics Calculated:**

| Metric | Description | Target |
|--------|-------------|--------|
| **Direction Accuracy** | % of correct up/down predictions | > 55% |
| **Precision (Bullish)** | True bullish / Predicted bullish | > 60% |
| **Precision (Bearish)** | True bearish / Predicted bearish | > 60% |
| **Sharpe Ratio** | Risk-adjusted returns if following signals | > 1.0 |
| **Max Drawdown** | Largest peak-to-trough decline | < 15% |
| **Calmar Ratio** | Annual return / Max drawdown | > 1.5 |

---

#### F. Alert Service (`/services/alerter.py`)

**Responsibilities:**
1. Send prediction alerts via multiple channels
2. Trigger high-confidence alerts
3. Send volatility warnings
4. Deliver daily summaries

**Alert Channels:**

| Channel | Library | Use Case |
|---------|---------|----------|
| **Email** | SendGrid / SES | Daily summaries |
| **Telegram** | python-telegram-bot | Real-time alerts |
| **WhatsApp** | Twilio | High-priority alerts |
| **Push Notification** | Firebase FCM | Mobile app users |

**Alert Types:**

```yaml
# config/alert_templates.yaml

alerts:
  daily_summary:
    trigger: "cron: 8:30 AM IST"
    template: |
      🌅 Good Morning! Here's your market prediction:
      
      📊 Nifty 50 Prediction: {trend} ({probability}%)
      📈 Expected Range: {range_low} - {range_high}
      🌍 Global Cues: US {us_status}, Asia {asia_status}
      📰 Sentiment: {sentiment_label}
      
      Confidence: {confidence}
      Regime: {regime}
  
  high_confidence:
    trigger: "probability > 80 OR probability < 20"
    template: |
      🚨 HIGH CONFIDENCE ALERT
      
      Nifty 50 is predicted to be strongly {trend}
      Probability: {probability}%
      
      Key Drivers:
      {top_3_drivers}
  
  volatility_warning:
    trigger: "india_vix > 20 OR vix_change > 15%"
    template: |
      ⚠️ VOLATILITY WARNING
      
      India VIX: {india_vix} ({vix_change}% change)
      Expected market turbulence today.
      
      Suggested action: Reduce position sizes.
```

---

## 6. Machine Learning Pipeline

### 6.1 Training Pipeline

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ML TRAINING PIPELINE                               │
└─────────────────────────────────────────────────────────────────────────────┘

 ┌─────────────────┐
 │  Raw Data       │
 │  (5 years)      │
 └────────┬────────┘
          │
          ▼
 ┌─────────────────┐
 │  Feature        │
 │  Engineering    │
 │  • 45+ features │
 └────────┬────────┘
          │
          ▼
 ┌─────────────────┐
 │  Train/Val/Test │
 │  Split          │
 │  70% / 15% / 15%│
 └────────┬────────┘
          │
          ▼
 ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
 │  Hyperparameter │     │  Cross          │     │  Model          │
 │  Tuning         │ ──▶ │  Validation     │ ──▶ │  Selection      │
 │  (Optuna)       │     │  (5-fold)       │     │                 │
 └─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Backtest       │
                                                 │  Validation     │
                                                 │  (Walk-Forward) │
                                                 └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Model          │
                                                 │  Registry       │
                                                 │  (Versioned)    │
                                                 └─────────────────┘
```

### 6.2 Model Configuration

```yaml
# config/model_config.yaml

xgboost:
  objective: "binary:logistic"
  eval_metric: "auc"
  max_depth: 6
  learning_rate: 0.05
  n_estimators: 500
  early_stopping_rounds: 50
  subsample: 0.8
  colsample_bytree: 0.8
  reg_alpha: 0.1
  reg_lambda: 1.0

regime_models:
  bull:
    max_depth: 5
    learning_rate: 0.03
    focus: "momentum_features"
  
  bear:
    max_depth: 7
    learning_rate: 0.05
    focus: "risk_features"
  
  sideways:
    max_depth: 4
    learning_rate: 0.02
    focus: "mean_reversion_features"

training:
  lookback_years: 5
  validation_split: 0.15
  test_split: 0.15
  cross_validation_folds: 5
  retrain_frequency: "monthly"
```

### 6.3 Feature Importance Tracking

```python
# Track and log feature importance for interpretability
FEATURE_IMPORTANCE_GROUPS = {
    "us_node": ["us_sp500_return", "us_nasdaq_return", "us_dxy_return", ...],
    "domestic_node": ["nifty_prev_return", "sgx_nifty_gap", "fii_flow", ...],
    "technical": ["nifty_rsi_14", "nifty_macd_signal", ...],
    "sentiment": ["sentiment_score", "geopolitical_risk_index", ...],
    "calendar": ["day_of_week", "is_expiry_week", ...]
}

# Output: Which node contributed most to today's prediction
# Example: "US Node (42%), Domestic Node (28%), Sentiment (15%)"
```

---

## 7. Frontend Dashboard

### 7.1 View Specifications

#### View 1: Global Heatmap

**Purpose:** Quick visual summary of global market status

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          GLOBAL MARKET HEATMAP                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│     ┌─────────────────────────────────────────────────────────────────┐    │
│     │                        WORLD MAP                                 │    │
│     │                                                                  │    │
│     │    🇺🇸 US        🇪🇺 EU       🇯🇵 JP       🇮🇳 IN               │    │
│     │   ████████    ████████    ████████    ████████                  │    │
│     │   +0.85%      -0.32%      +1.20%      (Pre)                     │    │
│     │   (Closed)    (Closed)    (Open)      9:15 AM                   │    │
│     │                                                                  │    │
│     └─────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│     ┌─────────┬─────────┬─────────┬─────────┬─────────┬─────────┐         │
│     │ S&P 500 │ Nasdaq  │   DAX   │ Nikkei  │  Gold   │   VIX   │         │
│     │ +0.85%  │ +1.12%  │ -0.32%  │ +1.20%  │ -0.15%  │  14.2   │         │
│     │ 🟢      │ 🟢      │ 🔴      │ 🟢      │ 🔴      │ 🟢 Low  │         │
│     └─────────┴─────────┴─────────┴─────────┴─────────┴─────────┘         │
│                                                                             │
│     SGX Nifty: 24,285 (+0.45%)  |  Last Updated: 8:30 AM IST               │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

#### View 2: Prediction Dial

**Purpose:** The main output — today's Nifty prediction

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NIFTY 50 PREDICTION                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                         ┌─────────────────┐                                 │
│                         │                 │                                 │
│                      ───┤     BULLISH     ├───                              │
│                   ╱     │                 │     ╲                           │
│                 ╱       │      72%        │       ╲                         │
│               ╱         │                 │         ╲                       │
│             ╱           └────────┬────────┘           ╲                     │
│           ╱                      │                      ╲                   │
│          ╱                       ▼                       ╲                  │
│     BEARISH ─────────────────────●─────────────────── BULLISH              │
│         0%              50%             100%                                │
│                                                                             │
│     ┌─────────────────────────────────────────────────────────────────┐    │
│     │  Confidence Interval: 65% - 79%                                 │    │
│     │  Expected Range: 24,150 - 24,380                                │    │
│     │  Current Regime: BULL                                           │    │
│     │  Model Confidence: HIGH (similar patterns: 847)                 │    │
│     └─────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│     Top Drivers:                                                            │
│     1. 🇺🇸 US Markets closed strong (+0.85%)                              │
│     2. 📈 SGX Nifty indicating +0.45% gap-up                              │
│     3. 💰 FII net buyers for 3 consecutive days                           │
│                                                                             │
│     ⚠️ Watch Out: EU markets closed weak, mid-day volatility possible     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

#### View 3: Correlated Pairs

**Purpose:** Show relationships between global indices and Nifty sectors

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CORRELATED PAIRS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌───────────────────────────────┐   ┌───────────────────────────────┐    │
│   │    Nasdaq vs Nifty IT         │   │    Gold vs Nifty              │    │
│   │         (r = 0.72)            │   │       (r = -0.35)             │    │
│   │                               │   │                               │    │
│   │    ·  ·  · ·                  │   │      ·                        │    │
│   │   ·  ·   ·  ·  ·              │   │    ·   ·  ·                   │    │
│   │  ·   ·  ·  ·    ·             │   │  ·    ·    ·  ·               │    │
│   │ ·   ·   ·    ·   ·            │   │    ·    ·     ·               │    │
│   │·    ·  ·  ·   ·    ·          │   │      ·  ·   ·                 │    │
│   │                               │   │                               │    │
│   └───────────────────────────────┘   └───────────────────────────────┘    │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │  CORRELATION MATRIX                                                 │  │
│   │                                                                     │  │
│   │              │ Nifty │ Bank │ IT   │ Pharma │                      │  │
│   │  ────────────┼───────┼──────┼──────┼────────┤                      │  │
│   │  S&P 500     │ 0.72  │ 0.68 │ 0.55 │ 0.42   │                      │  │
│   │  Nasdaq      │ 0.68  │ 0.52 │ 0.78 │ 0.38   │                      │  │
│   │  DXY         │-0.45  │-0.40 │-0.52 │-0.35   │                      │  │
│   │  Gold        │-0.35  │-0.30 │-0.25 │ 0.15   │                      │  │
│   │  Crude       │ 0.25  │ 0.22 │ 0.18 │-0.20   │                      │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

#### View 4: What-If Simulator (NEW)

**Purpose:** Let users test hypothetical scenarios

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         SCENARIO SIMULATOR                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   Configure Scenario:                                                       │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                     │  │
│   │  S&P 500 Change:     [-2.0%] ◀────●────────────────────────▶ [+2%] │  │
│   │                           Current: -1.5%                            │  │
│   │                                                                     │  │
│   │  Dollar Index (DXY): [-2.0%] ◀──────────────●──────────────▶ [+2%] │  │
│   │                           Current: +0.8%                            │  │
│   │                                                                     │  │
│   │  Gold Change:        [-2.0%] ◀────────●────────────────────▶ [+2%] │  │
│   │                           Current: +1.2%                            │  │
│   │                                                                     │  │
│   │  Crude Oil Change:   [-5.0%] ◀──────────────────●──────────▶ [+5%] │  │
│   │                           Current: +2.5%                            │  │
│   │                                                                     │  │
│   │  Sentiment Score:    [-1.0 ] ◀────────────●────────────────▶ [+1 ] │  │
│   │                           Current: -0.3 (Slightly Negative)         │  │
│   │                                                                     │  │
│   │  VIX Level:          [ 10  ] ◀──────────────────●──────────▶ [ 40] │  │
│   │                           Current: 22                               │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                          [  SIMULATE SCENARIO  ]                            │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │  SIMULATED PREDICTION                                               │  │
│   │                                                                     │  │
│   │  Predicted Trend:     BEARISH                                       │  │
│   │  Probability:         32% (vs baseline 72%)                         │  │
│   │  Expected Impact:     -1.8% on Nifty                                │  │
│   │  Expected Range:      23,850 - 24,050                               │  │
│   │                                                                     │  │
│   │  Key Drivers of Change:                                             │  │
│   │  • S&P 500 drop (-1.5%) contributes -0.9% to Nifty                 │  │
│   │  • Dollar strength (+0.8%) contributes -0.3% to Nifty              │  │
│   │  • High VIX (22) increases expected volatility by 40%              │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

#### View 5: Historical Accuracy (NEW)

**Purpose:** Build trust by showing past prediction performance

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PREDICTION HISTORY                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   MODEL ACCURACY (Last 30 Days)                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                     │  │
│   │  Direction Accuracy:  73% ████████████████████░░░░░░░              │  │
│   │  Bullish Precision:   68% ██████████████████░░░░░░░░░              │  │
│   │  Bearish Precision:   71% ███████████████████░░░░░░░░              │  │
│   │                                                                     │  │
│   │  Avg Predicted Move:  0.82%                                        │  │
│   │  Avg Actual Move:     0.91%                                        │  │
│   │  Correlation:         0.78                                         │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│   RECENT PREDICTIONS                                                        │
│   ┌──────────┬────────────┬──────────┬──────────┬──────────┬───────────┐  │
│   │   Date   │ Prediction │   Prob   │  Actual  │  Result  │  Error    │  │
│   ├──────────┼────────────┼──────────┼──────────┼──────────┼───────────┤  │
│   │ Jan 30   │  BULLISH   │   72%    │  +0.85%  │    ✅    │  +0.12%   │  │
│   │ Jan 29   │  BEARISH   │   38%    │  -0.42%  │    ✅    │  -0.08%   │  │
│   │ Jan 28   │  BULLISH   │   65%    │  -0.15%  │    ❌    │  -0.45%   │  │
│   │ Jan 27   │  NEUTRAL   │   52%    │  +0.22%  │    ✅    │  +0.02%   │  │
│   │ Jan 24   │  BULLISH   │   78%    │  +1.20%  │    ✅    │  +0.35%   │  │
│   └──────────┴────────────┴──────────┴──────────┴──────────┴───────────┘  │
│                                                                             │
│   ACCURACY BY REGIME                                                        │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                     │  │
│   │  BULL Regime:     78% accuracy (142 predictions)                   │  │
│   │  BEAR Regime:     71% accuracy (68 predictions)                    │  │
│   │  SIDEWAYS Regime: 65% accuracy (95 predictions)                    │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│   [Download Full History CSV]  [View Monthly Report]                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

#### View 6: Alert Configuration

**Purpose:** Let users set up personalized notifications

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ALERT SETTINGS                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   NOTIFICATION CHANNELS                                                     │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                     │  │
│   │  ☑ Email           your.email@example.com        [Verify]          │  │
│   │  ☑ Telegram        @your_username                [Connected ✓]     │  │
│   │  ☐ WhatsApp        +91-XXXXX-XXXXX               [Connect]         │  │
│   │  ☐ Push (Mobile)   Not configured                [Setup]           │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│   ALERT PREFERENCES                                                         │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                     │  │
│   │  ☑ Daily Morning Summary (8:30 AM IST)                             │  │
│   │  ☑ High Confidence Alerts (Probability > 80% or < 20%)             │  │
│   │  ☑ Volatility Warnings (India VIX > 20)                            │  │
│   │  ☐ Mid-Day Updates (1:30 PM IST)                                   │  │
│   │  ☑ End-of-Day Accuracy Report (3:45 PM IST)                        │  │
│   │                                                                     │  │
│   │  Custom Alert:                                                      │  │
│   │  ┌─────────────────────────────────────────────────────────────┐   │  │
│   │  │ Alert me when [SGX Nifty Gap] is [greater than] [1.0%]     │   │  │
│   │  │                                         [+ Add Condition]   │   │  │
│   │  └─────────────────────────────────────────────────────────────┘   │  │
│   │                                                                     │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                    [Save Preferences]    [Test Notification]                │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. Database Schema

### 8.1 PostgreSQL Tables

```sql
-- ============================================================================
-- MARKET DATA TABLES
-- ============================================================================

-- Global indices daily OHLC data
CREATE TABLE market_data_daily (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    date DATE NOT NULL,
    open DECIMAL(12, 4),
    high DECIMAL(12, 4),
    low DECIMAL(12, 4),
    close DECIMAL(12, 4),
    volume BIGINT,
    adjusted_close DECIMAL(12, 4),
    pct_change DECIMAL(8, 4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(symbol, date)
);

-- Index for fast lookups
CREATE INDEX idx_market_data_symbol_date ON market_data_daily(symbol, date DESC);

-- Intraday data for SGX Nifty and real-time tracking
CREATE TABLE market_data_intraday (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    price DECIMAL(12, 4),
    volume BIGINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_intraday_symbol_time ON market_data_intraday(symbol, timestamp DESC);

-- ============================================================================
-- INSTITUTIONAL FLOW DATA
-- ============================================================================

CREATE TABLE institutional_flows (
    id BIGSERIAL PRIMARY KEY,
    date DATE NOT NULL UNIQUE,
    fii_buy DECIMAL(14, 2),          -- in Crores
    fii_sell DECIMAL(14, 2),
    fii_net DECIMAL(14, 2),
    dii_buy DECIMAL(14, 2),
    dii_sell DECIMAL(14, 2),
    dii_net DECIMAL(14, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- NEWS AND SENTIMENT
-- ============================================================================

CREATE TABLE news_headlines (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(50),
    headline TEXT NOT NULL,
    url TEXT,
    published_at TIMESTAMP,
    sentiment_score DECIMAL(4, 3),   -- -1.000 to +1.000
    sentiment_label VARCHAR(20),      -- POSITIVE, NEGATIVE, NEUTRAL
    keywords TEXT[],
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_news_published ON news_headlines(published_at DESC);
CREATE INDEX idx_news_sentiment ON news_headlines(sentiment_score);

-- ============================================================================
-- PREDICTIONS
-- ============================================================================

CREATE TABLE predictions (
    id BIGSERIAL PRIMARY KEY,
    prediction_date DATE NOT NULL,
    generated_at TIMESTAMP NOT NULL,
    
    -- Prediction output
    trend VARCHAR(10) NOT NULL,       -- BULLISH, BEARISH, NEUTRAL
    probability DECIMAL(5, 2),        -- 0.00 to 100.00
    confidence_low DECIMAL(5, 2),
    confidence_high DECIMAL(5, 2),
    expected_low DECIMAL(12, 2),
    expected_high DECIMAL(12, 2),
    
    -- Model metadata
    regime VARCHAR(10),               -- BULL, BEAR, SIDEWAYS
    model_version VARCHAR(20),
    features_hash VARCHAR(64),        -- Hash of input features for debugging
    
    -- Actual results (filled after market close)
    actual_open DECIMAL(12, 2),
    actual_close DECIMAL(12, 2),
    actual_return DECIMAL(6, 4),
    prediction_correct BOOLEAN,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(prediction_date)
);

CREATE INDEX idx_predictions_date ON predictions(prediction_date DESC);

-- ============================================================================
-- FEATURE STORE
-- ============================================================================

CREATE TABLE feature_store (
    id BIGSERIAL PRIMARY KEY,
    date DATE NOT NULL,
    features JSONB NOT NULL,          -- All 45+ features as JSON
    node_scores JSONB,                -- Individual node contributions
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(date)
);

-- ============================================================================
-- MODEL REGISTRY
-- ============================================================================

CREATE TABLE model_registry (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(50) NOT NULL,
    version VARCHAR(20) NOT NULL,
    regime VARCHAR(10),
    file_path TEXT NOT NULL,
    
    -- Performance metrics
    accuracy DECIMAL(5, 4),
    precision_bull DECIMAL(5, 4),
    precision_bear DECIMAL(5, 4),
    sharpe_ratio DECIMAL(6, 4),
    
    -- Metadata
    trained_on DATE,
    training_samples INT,
    is_active BOOLEAN DEFAULT FALSE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(model_name, version)
);

-- ============================================================================
-- USER MANAGEMENT & ALERTS
-- ============================================================================

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(100),
    telegram_chat_id VARCHAR(50),
    phone VARCHAR(20),
    
    -- Preferences
    alert_preferences JSONB DEFAULT '{}',
    timezone VARCHAR(50) DEFAULT 'Asia/Kolkata',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE alert_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id),
    alert_type VARCHAR(50),
    channel VARCHAR(20),              -- email, telegram, whatsapp
    content TEXT,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    delivered BOOLEAN DEFAULT FALSE,
    error_message TEXT
);

-- ============================================================================
-- BACKTEST RESULTS
-- ============================================================================

CREATE TABLE backtest_runs (
    id SERIAL PRIMARY KEY,
    run_name VARCHAR(100),
    model_version VARCHAR(20),
    start_date DATE,
    end_date DATE,
    
    -- Aggregate metrics
    total_predictions INT,
    direction_accuracy DECIMAL(5, 4),
    precision_bull DECIMAL(5, 4),
    precision_bear DECIMAL(5, 4),
    sharpe_ratio DECIMAL(6, 4),
    max_drawdown DECIMAL(6, 4),
    calmar_ratio DECIMAL(6, 4),
    
    -- Detailed results
    daily_results JSONB,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 8.2 Redis Data Structures

```python
# Redis Key Schema

REDIS_KEYS = {
    # Real-time market prices (expires after 5 minutes)
    "price:{symbol}": {
        "type": "hash",
        "fields": ["price", "change", "pct_change", "timestamp"],
        "ttl": 300
    },
    
    # Latest prediction (expires after 24 hours)
    "prediction:latest": {
        "type": "hash",
        "fields": ["trend", "probability", "regime", "generated_at"],
        "ttl": 86400
    },
    
    # Feature cache (expires after 1 hour)
    "features:{date}": {
        "type": "string",  # JSON blob
        "ttl": 3600
    },
    
    # News sentiment cache (expires after 15 minutes)
    "sentiment:current": {
        "type": "hash",
        "fields": ["score", "label", "headline_count", "updated_at"],
        "ttl": 900
    },
    
    # Rate limiting for API
    "ratelimit:{user_id}:{endpoint}": {
        "type": "string",
        "ttl": 60
    },
    
    # Real-time WebSocket subscriptions
    "ws:subscribers": {
        "type": "set"
    },
    
    # Circuit breaker state
    "circuit:{service}": {
        "type": "hash",
        "fields": ["state", "failures", "last_failure", "recovery_at"]
    }
}
```

---

## 9. API Specification

### 9.1 REST API Endpoints

```yaml
openapi: 3.0.0
info:
  title: Artha.ai Global Market Predictive Engine API
  version: 1.0.0
  description: API for Indian market predictions based on global cues

servers:
  - url: https://api.artha.ai/v1
    description: Production
  - url: http://localhost:8000/v1
    description: Development

paths:
  # ========================================
  # PREDICTION ENDPOINTS
  # ========================================
  
  /predictions/latest:
    get:
      summary: Get latest Nifty 50 prediction
      tags: [Predictions]
      responses:
        200:
          description: Latest prediction
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PredictionResponse'
  
  /predictions/history:
    get:
      summary: Get historical predictions
      tags: [Predictions]
      parameters:
        - name: start_date
          in: query
          schema:
            type: string
            format: date
        - name: end_date
          in: query
          schema:
            type: string
            format: date
        - name: limit
          in: query
          schema:
            type: integer
            default: 30
      responses:
        200:
          description: List of historical predictions
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/PredictionWithActual'
  
  /predictions/simulate:
    post:
      summary: Run what-if simulation
      tags: [Predictions]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SimulationRequest'
      responses:
        200:
          description: Simulated prediction
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/SimulationResponse'
  
  # ========================================
  # MARKET DATA ENDPOINTS
  # ========================================
  
  /market/global-status:
    get:
      summary: Get current status of all global markets
      tags: [Market Data]
      responses:
        200:
          description: Global market status
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/GlobalMarketStatus'
  
  /market/node-scores:
    get:
      summary: Get current node scores and contributions
      tags: [Market Data]
      responses:
        200:
          description: Node scores breakdown
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/NodeScores'
  
  /market/correlations:
    get:
      summary: Get correlation matrix between indices
      tags: [Market Data]
      parameters:
        - name: lookback_days
          in: query
          schema:
            type: integer
            default: 252
      responses:
        200:
          description: Correlation matrix
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/CorrelationMatrix'
  
  # ========================================
  # BACKTEST ENDPOINTS
  # ========================================
  
  /backtests:
    get:
      summary: List all backtest runs
      tags: [Backtests]
      responses:
        200:
          description: List of backtest runs
    
    post:
      summary: Trigger a new backtest
      tags: [Backtests]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BacktestRequest'
      responses:
        202:
          description: Backtest started
  
  /backtests/{backtest_id}:
    get:
      summary: Get backtest results
      tags: [Backtests]
      parameters:
        - name: backtest_id
          in: path
          required: true
          schema:
            type: integer
      responses:
        200:
          description: Backtest results
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/BacktestResult'
  
  # ========================================
  # ALERT ENDPOINTS
  # ========================================
  
  /alerts/preferences:
    get:
      summary: Get user alert preferences
      tags: [Alerts]
      security:
        - bearerAuth: []
      responses:
        200:
          description: Alert preferences
    
    put:
      summary: Update alert preferences
      tags: [Alerts]
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/AlertPreferences'
      responses:
        200:
          description: Preferences updated
  
  /alerts/test:
    post:
      summary: Send a test notification
      tags: [Alerts]
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                channel:
                  type: string
                  enum: [email, telegram, whatsapp]
      responses:
        200:
          description: Test notification sent

components:
  schemas:
    PredictionResponse:
      type: object
      properties:
        trend:
          type: string
          enum: [BULLISH, BEARISH, NEUTRAL]
        probability:
          type: number
          format: float
          minimum: 0
          maximum: 100
        confidence_interval:
          type: object
          properties:
            low:
              type: number
            high:
              type: number
        expected_range:
          type: object
          properties:
            low:
              type: number
            high:
              type: number
        regime:
          type: string
          enum: [BULL, BEAR, SIDEWAYS]
        model_version:
          type: string
        generated_at:
          type: string
          format: date-time
        top_drivers:
          type: array
          items:
            type: object
            properties:
              factor:
                type: string
              contribution:
                type: number
              description:
                type: string
        disclaimer:
          type: string
    
    SimulationRequest:
      type: object
      properties:
        sp500_change:
          type: number
          description: "S&P 500 % change (-5 to +5)"
        nasdaq_change:
          type: number
        dxy_change:
          type: number
        gold_change:
          type: number
        crude_change:
          type: number
        sentiment_score:
          type: number
          minimum: -1
          maximum: 1
        vix_level:
          type: number
          minimum: 10
          maximum: 80
    
    GlobalMarketStatus:
      type: object
      properties:
        us:
          $ref: '#/components/schemas/MarketNode'
        europe:
          $ref: '#/components/schemas/MarketNode'
        asia:
          $ref: '#/components/schemas/MarketNode'
        commodities:
          $ref: '#/components/schemas/MarketNode'
        sgx_nifty:
          type: object
          properties:
            price:
              type: number
            change:
              type: number
            gap_percent:
              type: number
        last_updated:
          type: string
          format: date-time
    
    MarketNode:
      type: object
      properties:
        status:
          type: string
          enum: [OPEN, CLOSED, PRE_MARKET]
        overall_change:
          type: number
        indices:
          type: array
          items:
            type: object
            properties:
              symbol:
                type: string
              name:
                type: string
              price:
                type: number
              change:
                type: number
              pct_change:
                type: number
    
    NodeScores:
      type: object
      properties:
        us_node:
          type: object
          properties:
            weight:
              type: number
            score:
              type: number
            contribution:
              type: number
        domestic_node:
          type: object
        eu_node:
          type: object
        asia_node:
          type: object
        commodity_node:
          type: object
        vix_node:
          type: object
        geopolitics_node:
          type: object
        total_score:
          type: number

  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

### 9.2 WebSocket API

```python
# WebSocket endpoint for real-time updates

"""
WebSocket URL: wss://api.artha.ai/ws

Authentication:
  - Send JWT token in first message after connection

Message Types:

1. SUBSCRIBE
   Client -> Server
   {
     "type": "subscribe",
     "channels": ["prediction", "market_status", "sgx_nifty"]
   }

2. PREDICTION_UPDATE
   Server -> Client
   {
     "type": "prediction_update",
     "data": {
       "trend": "BULLISH",
       "probability": 72.5,
       "generated_at": "2025-01-30T08:30:00+05:30"
     }
   }

3. MARKET_UPDATE
   Server -> Client (every 30 seconds during market hours)
   {
     "type": "market_update",
     "data": {
       "sgx_nifty": {"price": 24285, "change": 0.45},
       "us_futures": {"es": 0.12, "nq": 0.18},
       "asia": {"nikkei": 1.2, "kospi": 0.8}
     }
   }

4. ALERT
   Server -> Client
   {
     "type": "alert",
     "alert_type": "high_confidence",
     "data": {
       "message": "High confidence BULLISH signal detected",
       "probability": 85
     }
   }

5. HEARTBEAT
   Server -> Client (every 30 seconds)
   {
     "type": "heartbeat",
     "timestamp": "2025-01-30T08:30:00+05:30"
   }
"""
```

---

## 10. Deployment Architecture

### 10.1 Infrastructure Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DEPLOYMENT ARCHITECTURE                              │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │   Cloudflare    │
                              │   (CDN + WAF)   │
                              └────────┬────────┘
                                       │
                              ┌────────▼────────┐
                              │  Load Balancer  │
                              │   (AWS ALB)     │
                              └────────┬────────┘
                                       │
                 ┌─────────────────────┼─────────────────────┐
                 │                     │                     │
        ┌────────▼────────┐   ┌────────▼────────┐   ┌────────▼────────┐
        │   Next.js App   │   │   Next.js App   │   │   Next.js App   │
        │   (Vercel)      │   │   (Vercel)      │   │   (Vercel)      │
        └────────┬────────┘   └────────┬────────┘   └────────┬────────┘
                 │                     │                     │
                 └─────────────────────┼─────────────────────┘
                                       │
                              ┌────────▼────────┐
                              │   API Gateway   │
                              │   (AWS API GW)  │
                              └────────┬────────┘
                                       │
                 ┌─────────────────────┼─────────────────────┐
                 │                     │                     │
        ┌────────▼────────┐   ┌────────▼────────┐   ┌────────▼────────┐
        │  FastAPI Pod 1  │   │  FastAPI Pod 2  │   │  FastAPI Pod 3  │
        │  (ECS Fargate)  │   │  (ECS Fargate)  │   │  (ECS Fargate)  │
        └────────┬────────┘   └────────┬────────┘   └────────┬────────┘
                 │                     │                     │
                 └─────────────────────┼─────────────────────┘
                                       │
              ┌────────────────────────┼────────────────────────┐
              │                        │                        │
     ┌────────▼────────┐      ┌────────▼────────┐      ┌────────▼────────┐
     │   PostgreSQL    │      │     Redis       │      │   Celery        │
     │   (AWS RDS)     │      │ (ElastiCache)   │      │   Workers       │
     │                 │      │                 │      │  (ECS Fargate)  │
     └─────────────────┘      └─────────────────┘      └─────────────────┘
```

### 10.2 Docker Compose (Development)

```yaml
# docker-compose.yml

version: '3.8'

services:
  # FastAPI Backend
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/artha
      - REDIS_URL=redis://redis:6379/0
      - ENVIRONMENT=development
    depends_on:
      - db
      - redis
    volumes:
      - ./backend:/app
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  # Celery Worker
  celery_worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/artha
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - db
      - redis
    volumes:
      - ./backend:/app
    command: celery -A tasks.celery_app worker --loglevel=info

  # Celery Beat (Scheduler)
  celery_beat:
    build:
      context: ./backend
      dockerfile: Dockerfile
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/artha
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - db
      - redis
    volumes:
      - ./backend:/app
    command: celery -A tasks.celery_app beat --loglevel=info

  # PostgreSQL Database
  db:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
      - POSTGRES_DB=artha
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  # Redis
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  # Next.js Frontend
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    volumes:
      - ./frontend:/app
      - /app/node_modules
    command: npm run dev

volumes:
  postgres_data:
  redis_data:
```

### 10.3 Backend Dockerfile

```dockerfile
# backend/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Default command
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 10.4 Environment Variables

```bash
# .env.example

# =============================================================================
# APPLICATION
# =============================================================================
ENVIRONMENT=development
DEBUG=true
SECRET_KEY=your-secret-key-here
API_VERSION=v1

# =============================================================================
# DATABASE
# =============================================================================
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/artha
DATABASE_POOL_SIZE=10
DATABASE_MAX_OVERFLOW=20

# =============================================================================
# REDIS
# =============================================================================
REDIS_URL=redis://localhost:6379/0
REDIS_CACHE_TTL=300

# =============================================================================
# EXTERNAL APIs
# =============================================================================
NEWS_API_KEY=your-newsapi-key
GNEWS_API_KEY=your-gnews-key

# =============================================================================
# ALERTS
# =============================================================================
SENDGRID_API_KEY=your-sendgrid-key
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
TWILIO_ACCOUNT_SID=your-twilio-sid
TWILIO_AUTH_TOKEN=your-twilio-token
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886

# =============================================================================
# ML MODEL
# =============================================================================
MODEL_PATH=/app/models/artifacts
ACTIVE_MODEL_VERSION=v1.0.0

# =============================================================================
# CELERY
# =============================================================================
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# =============================================================================
# CORS
# =============================================================================
ALLOWED_ORIGINS=http://localhost:3000,https://artha.ai
```

---

## 11. Implementation Roadmap

### 11.1 Phase Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         IMPLEMENTATION PHASES                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  PHASE 1: Foundation (Weeks 1-2)                                           │
│  ════════════════════════════════                                          │
│  • Project setup & CI/CD pipeline                                          │
│  • FastAPI boilerplate with health checks                                  │
│  • Database schema & migrations                                            │
│  • yfinance integration for US/India data                                  │
│  • Basic data collection cron jobs                                         │
│                                                                             │
│  PHASE 2: Data Pipeline (Weeks 3-4)                                        │
│  ═════════════════════════════════                                         │
│  • Complete data collector for all 7 nodes                                 │
│  • Timezone normalization service                                          │
│  • Technical indicator calculations                                        │
│  • News fetching & storage                                                 │
│  • Redis caching layer                                                     │
│                                                                             │
│  PHASE 3: ML Pipeline (Weeks 5-6)                                          │
│  ════════════════════════════════                                          │
│  • Feature engineering pipeline                                            │
│  • FinBERT sentiment analysis integration                                  │
│  • XGBoost model training script                                           │
│  • Regime detection logic                                                  │
│  • Backtesting framework                                                   │
│                                                                             │
│  PHASE 4: Inference & API (Weeks 7-8)                                      │
│  ════════════════════════════════════                                      │
│  • ML inference service                                                    │
│  • REST API endpoints                                                      │
│  • WebSocket real-time updates                                             │
│  • Confidence interval calculation                                         │
│  • Model versioning & registry                                             │
│                                                                             │
│  PHASE 5: Frontend (Weeks 9-10)                                            │
│  ══════════════════════════════                                            │
│  • Next.js project setup with Shadcn/UI                                    │
│  • Global Heatmap view                                                     │
│  • Prediction Dial view                                                    │
│  • Correlated Pairs view                                                   │
│  • Mobile-responsive design                                                │
│                                                                             │
│  PHASE 6: Advanced Features (Weeks 11-12)                                  │
│  ════════════════════════════════════════                                  │
│  • What-If Simulator                                                       │
│  • Historical Accuracy dashboard                                           │
│  • Alert system (Email, Telegram)                                          │
│  • User authentication & preferences                                       │
│                                                                             │
│  PHASE 7: Production (Weeks 13-14)                                         │
│  ═════════════════════════════════                                         │
│  • AWS infrastructure setup                                                │
│  • Performance optimization                                                │
│  • Security hardening                                                      │
│  • Monitoring & logging (DataDog/CloudWatch)                               │
│  • Load testing & go-live                                                  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 11.2 Detailed Task Breakdown

#### Phase 1: Foundation (Weeks 1-2)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 1.1 | Initialize Git repo, setup branch protection | 2 |
| 1.2 | Create FastAPI project structure | 4 |
| 1.3 | Setup PostgreSQL with SQLAlchemy models | 6 |
| 1.4 | Create Alembic migrations | 4 |
| 1.5 | Setup Redis connection | 2 |
| 1.6 | Implement yfinance data fetcher | 8 |
| 1.7 | Create basic Celery task for data collection | 6 |
| 1.8 | Setup Docker Compose for local dev | 4 |
| 1.9 | Write unit tests for data fetcher | 6 |
| 1.10 | Setup GitHub Actions CI pipeline | 4 |

**Deliverable:** Working data collection for US indices (S&P 500, Nasdaq, DXY)

---

#### Phase 2: Data Pipeline (Weeks 3-4)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 2.1 | Add EU indices data collection | 4 |
| 2.2 | Add Asia indices data collection | 4 |
| 2.3 | Add Commodity data collection | 4 |
| 2.4 | Add VIX data collection | 2 |
| 2.5 | Implement FII/DII scraper (NSE India) | 8 |
| 2.6 | Implement SGX Nifty fetcher | 6 |
| 2.7 | Build timezone normalization utility | 6 |
| 2.8 | Implement technical indicators (RSI, MACD, BB) | 8 |
| 2.9 | Setup NewsAPI integration | 4 |
| 2.10 | Implement Redis caching layer | 4 |
| 2.11 | Create circuit breaker for API calls | 4 |
| 2.12 | Write integration tests | 6 |

**Deliverable:** Complete data pipeline collecting all 7 nodes

---

#### Phase 3: ML Pipeline (Weeks 5-6)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 3.1 | Design feature engineering pipeline | 4 |
| 3.2 | Implement lag features | 4 |
| 3.3 | Implement calendar features | 4 |
| 3.4 | Setup FinBERT model for sentiment | 8 |
| 3.5 | Create sentiment aggregation logic | 4 |
| 3.6 | Build feature store service | 6 |
| 3.7 | Create XGBoost training script | 8 |
| 3.8 | Implement hyperparameter tuning (Optuna) | 6 |
| 3.9 | Build regime detection logic | 6 |
| 3.10 | Create backtesting framework | 10 |
| 3.11 | Generate initial trained models | 4 |
| 3.12 | Document model performance metrics | 4 |

**Deliverable:** Trained XGBoost models for all 3 regimes with backtesting results

---

#### Phase 4: Inference & API (Weeks 7-8)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 4.1 | Build ML inference service | 8 |
| 4.2 | Implement confidence interval calculation | 6 |
| 4.3 | Create prediction API endpoints | 6 |
| 4.4 | Create market data API endpoints | 4 |
| 4.5 | Implement simulation endpoint | 6 |
| 4.6 | Setup WebSocket server | 8 |
| 4.7 | Build real-time price streaming | 6 |
| 4.8 | Create model registry service | 4 |
| 4.9 | Implement API rate limiting | 4 |
| 4.10 | Generate OpenAPI documentation | 2 |
| 4.11 | Write API integration tests | 6 |

**Deliverable:** Complete REST API with WebSocket support

---

#### Phase 5: Frontend (Weeks 9-10)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 5.1 | Initialize Next.js project | 2 |
| 5.2 | Setup Tailwind CSS & Shadcn/UI | 4 |
| 5.3 | Create API client hooks | 4 |
| 5.4 | Build Global Heatmap component | 10 |
| 5.5 | Build Prediction Dial component | 8 |
| 5.6 | Build Node Cards component | 6 |
| 5.7 | Build Correlated Pairs scatter plots | 8 |
| 5.8 | Build Correlation Matrix heatmap | 6 |
| 5.9 | Implement WebSocket integration | 6 |
| 5.10 | Create responsive mobile layout | 8 |
| 5.11 | Add loading states & error handling | 4 |

**Deliverable:** Core dashboard with 3 main views

---

#### Phase 6: Advanced Features (Weeks 11-12)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 6.1 | Build What-If Simulator UI | 10 |
| 6.2 | Build Historical Accuracy view | 8 |
| 6.3 | Create prediction history table | 4 |
| 6.4 | Setup email alert service | 6 |
| 6.5 | Setup Telegram bot integration | 6 |
| 6.6 | Build Alert Configuration UI | 6 |
| 6.7 | Implement user authentication (NextAuth) | 8 |
| 6.8 | Create user preferences storage | 4 |
| 6.9 | Add dark mode support | 4 |
| 6.10 | Performance optimization (caching, lazy load) | 6 |

**Deliverable:** Full-featured dashboard with alerts

---

#### Phase 7: Production (Weeks 13-14)

| Task | Description | Estimated Hours |
|------|-------------|-----------------|
| 7.1 | Setup AWS infrastructure (Terraform) | 12 |
| 7.2 | Configure RDS PostgreSQL | 4 |
| 7.3 | Configure ElastiCache Redis | 4 |
| 7.4 | Deploy backend to ECS Fargate | 8 |
| 7.5 | Deploy frontend to Vercel | 4 |
| 7.6 | Setup CloudWatch monitoring | 6 |
| 7.7 | Configure alerts & dashboards | 4 |
| 7.8 | Security audit & hardening | 8 |
| 7.9 | Load testing with Locust | 6 |
| 7.10 | Documentation & runbooks | 6 |
| 7.11 | Go-live checklist & deployment | 4 |

**Deliverable:** Production-ready system on AWS

---

## 12. Risk & Compliance

### 12.1 Regulatory Disclaimer

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DISCLAIMER                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  This system provides PREDICTIONS, not financial advice.                    │
│                                                                             │
│  • The predictions are generated by machine learning models trained on      │
│    historical data and may not accurately predict future market movements.  │
│                                                                             │
│  • Past performance does not guarantee future results.                      │
│                                                                             │
│  • Users should conduct their own research and consult with qualified       │
│    financial advisors before making investment decisions.                   │
│                                                                             │
│  • The creators of this system are not liable for any financial losses      │
│    incurred based on the predictions provided.                              │
│                                                                             │
│  • This system is not registered with SEBI (Securities and Exchange Board   │
│    of India) as an investment advisor.                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.2 Risk Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **API Rate Limits** | High | Medium | Use multiple API keys, implement caching |
| **Data Source Failure** | Medium | High | Circuit breakers, fallback sources |
| **Model Drift** | Medium | High | Monthly retraining, performance monitoring |
| **Overfitting** | Medium | High | Walk-forward validation, regularization |
| **Market Regime Change** | Medium | High | Regime-specific models, confidence scoring |
| **Server Downtime** | Low | High | Multi-AZ deployment, health checks |
| **Data Breach** | Low | Critical | Encryption, access controls, audit logs |

### 12.3 Monitoring & Alerts

```yaml
# Operational alerts configuration

alerts:
  prediction_accuracy:
    condition: "7-day rolling accuracy < 50%"
    severity: critical
    action: "Pause predictions, trigger investigation"
  
  data_freshness:
    condition: "data_age > 30 minutes during market hours"
    severity: high
    action: "Alert on-call, check data sources"
  
  api_latency:
    condition: "p95_latency > 2000ms"
    severity: medium
    action: "Scale up resources"
  
  error_rate:
    condition: "5xx_errors > 1% in 5 minutes"
    severity: high
    action: "Alert on-call, check logs"
  
  model_confidence:
    condition: "avg_confidence < 30% for 3 consecutive days"
    severity: medium
    action: "Review feature distributions, check for drift"
```

### 12.4 Data Privacy

| Data Type | Storage | Retention | Access |
|-----------|---------|-----------|--------|
| Market Data | PostgreSQL | Indefinite | Public |
| User Email | PostgreSQL (encrypted) | Until account deletion | User + Admin |
| Alert Preferences | PostgreSQL | Until account deletion | User only |
| Prediction History | PostgreSQL | 2 years | User + Admin |
| API Logs | CloudWatch | 90 days | Admin only |

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| **OHLC** | Open, High, Low, Close - standard price data format |
| **DII** | Domestic Institutional Investors (Indian mutual funds, insurance) |
| **FII** | Foreign Institutional Investors (foreign funds investing in India) |
| **SGX Nifty** | Singapore Exchange-traded Nifty futures (pre-market indicator) |
| **VIX** | Volatility Index - measures expected market volatility |
| **RSI** | Relative Strength Index - momentum oscillator |
| **MACD** | Moving Average Convergence Divergence - trend indicator |
| **FinBERT** | Finance-specific BERT model for sentiment analysis |
| **Walk-Forward** | Backtesting method that mimics real trading conditions |

---

## Appendix B: References

1. **yfinance Documentation**: https://pypi.org/project/yfinance/
2. **FinBERT Paper**: https://arxiv.org/abs/1908.10063
3. **XGBoost Documentation**: https://xgboost.readthedocs.io/
4. **NSE India Data**: https://www.nseindia.com/
5. **FastAPI Documentation**: https://fastapi.tiangolo.com/
6. **Next.js Documentation**: https://nextjs.org/docs
7. **Shadcn/UI**: https://ui.shadcn.com/

---

**Document Version:** 2.0  
**Last Updated:** January 2025  
**Author:** Artha.ai Engineering Team  
**Status:** Approved for Implementation