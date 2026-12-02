#!/usr/bin/env bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=========================================================="
echo "   🚀 Starting Llama 3 Local AI Coding Assistant"
echo "=========================================================="

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    echo "⚠️  Ollama binary not found in PATH."
    echo "Please ensure Ollama is installed from https://ollama.com"
fi

# Check Python 3
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed."
    exit 1
fi

# Set up virtual environment
VENV_DIR="$DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating Python virtual environment in .venv..."
    python3 -m venv "$VENV_DIR"
fi

echo "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

echo "Installing/verifying backend dependencies..."
pip install -q -r "$DIR/backend/requirements.txt"

# Launch Backend
echo "Starting backend server on http://localhost:8000..."
echo "Open your browser to: http://localhost:8000"
echo "----------------------------------------------------------"
echo "Press Ctrl+C to stop the assistant."
echo "=========================================================="

# Automatically open the web browser on macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    (sleep 1.5 && open "http://localhost:8000") &
fi

cd "$DIR/backend"
python3 main.py
