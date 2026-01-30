# 🌍 Artha.ai - Global Market Predictive Engine

> **Predict Nifty 50 trends using global market signals, ML, and NLP sentiment analysis**

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📋 Overview

Artha.ai is an intelligent dashboard that predicts daily trends for **Nifty 50** and **Indian Precious Metals** by analyzing:

- 🇺🇸 **US Markets** (S&P 500, Nasdaq, DXY) - 35% weight
- 🇮🇳 **Domestic Indicators** (SGX Nifty, FII/DII flows) - 20% weight
- 🇪🇺 **European Markets** (DAX, FTSE) - 12% weight
- 🇯🇵 **Asian Markets** (Nikkei, KOSPI) - 10% weight
- 📊 **Commodities** (Gold, Silver, Crude) - 10% weight
- 📈 **VIX/Fear Indicators** - 8% weight
- 📰 **Geopolitical Sentiment** (NLP) - 5% weight

---

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local development)
- Node.js 18+ (for frontend - Phase 5)

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/artha-ai.git
cd artha-ai
```

### 2. Set Up Environment Variables

```bash
cp backend/env.example backend/.env
# Edit backend/.env with your API keys
```

### 3. Start with Docker Compose

```bash
# Start all services (PostgreSQL, Redis, Backend)
docker-compose up -d

# View logs
docker-compose logs -f backend

# Check health
curl http://localhost:8000/health
```

### 4. Access the Application

| Service | URL |
|---------|-----|
| **API Docs** | http://localhost:8000/docs |
| **Health Check** | http://localhost:8000/health |
| **PostgreSQL** | localhost:5432 |
| **Redis** | localhost:6379 |

---

## 🏗️ Project Structure

```
artha-ai/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # FastAPI application
│   │   ├── config.py         # Settings management
│   │   └── dependencies.py   # Dependency injection
│   ├── api/
│   │   └── v1/               # API routes
│   ├── services/
│   │   ├── collector.py      # Data ingestion
│   │   ├── processor.py      # Feature engineering
│   │   ├── model.py          # ML inference
│   │   └── alerter.py        # Notifications
│   ├── db/
│   │   └── models.py         # SQLAlchemy models
│   ├── models/
│   │   └── artifacts/        # Trained ML models
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                  # Next.js app (Phase 5)
├── docker-compose.yml
└── README.md
```

---

## 🔧 Development

### Local Development (without Docker)

```bash
# Create virtual environment
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp env.example .env

# Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Running Tests

```bash
cd backend
pytest -v --cov=app tests/
```

### Code Quality

```bash
# Format code
black .
isort .

# Lint
ruff check .

# Type check
mypy app/
```

---

## 📡 API Endpoints

### Health Checks

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Root endpoint with API info |
| `/health` | GET | Health status with dependencies |
| `/health/ready` | GET | Kubernetes readiness probe |
| `/health/live` | GET | Kubernetes liveness probe |

### Predictions (Coming Soon)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/predictions/latest` | GET | Latest Nifty 50 prediction |
| `/api/v1/predictions/history` | GET | Historical predictions |
| `/api/v1/predictions/simulate` | POST | What-if simulation |

### Market Data (Coming Soon)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/market/global-status` | GET | Global market status |
| `/api/v1/market/node-scores` | GET | Node contribution breakdown |

---

## 🐳 Docker Commands

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# Rebuild after code changes
docker-compose up -d --build backend

# View logs
docker-compose logs -f backend

# Access PostgreSQL
docker-compose exec db psql -U postgres -d artha

# Access Redis CLI
docker-compose exec redis redis-cli

# Run with dev tools (Redis Commander)
docker-compose --profile dev-tools up -d
```

---

## 📈 Implementation Roadmap

| Phase | Description | Status |
|-------|-------------|--------|
| **Phase 1** | Project Scaffolding & FastAPI Setup | ✅ Complete |
| **Phase 2** | Data Pipeline (All 7 Nodes) | 🔄 Next |
| **Phase 3** | ML Pipeline & Model Training | ⏳ Pending |
| **Phase 4** | Inference API & WebSocket | ⏳ Pending |
| **Phase 5** | Next.js Frontend | ⏳ Pending |
| **Phase 6** | Advanced Features & Alerts | ⏳ Pending |
| **Phase 7** | Production Deployment | ⏳ Pending |

---

## ⚠️ Disclaimer

> **This system provides PREDICTIONS, not financial advice.**
>
> - Predictions are generated by machine learning models and may not accurately predict future movements.
> - Past performance does not guarantee future results.
> - Consult a qualified financial advisor before making investment decisions.
> - The creators are not liable for any financial losses.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

**Built with ❤️ for Indian Markets**
