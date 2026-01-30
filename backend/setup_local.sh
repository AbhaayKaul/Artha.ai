#!/bin/bash
# =============================================================================
# Artha.ai - Local Development Setup Script
# Run this script to set up the development environment without Docker
# =============================================================================

set -e

echo "🚀 Setting up Artha.ai local development environment..."

# Navigate to backend directory
cd "$(dirname "$0")"

# Check Python version
echo "📌 Checking Python version..."
python3 --version

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install lightweight dependencies
echo "📥 Installing dependencies (lightweight version)..."
pip install -r requirements-lite.txt

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "📄 Creating .env file from template..."
    cp env.example .env
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "To start the server, run:"
echo "  cd backend"
echo "  source venv/bin/activate"
echo "  uvicorn app.main:app --reload --port 8000"
echo ""
echo "Then open: http://localhost:8000/docs"
echo ""
