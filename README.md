# 🦙 Llama 3 Local AI Coding Assistant

A full-stack, 100% private, local AI coding assistant powered by **Llama 3** (and any local Ollama model) running via **Ollama**.

---

## 🌟 Highlights

- **100% Private & Offline**: All inference runs locally on your machine via Ollama. No code leaves your computer.
- **High-Throughput Streaming & Keep-Alive**: Persistent `httpx.AsyncClient` connection pooling, TTL model resolution caching (eliminating redundant `/api/tags` lookups), and immediate upstream stream cancellation on client disconnect.
- **Context Window & Telemetry Controls**: Configurable `num_ctx` (default `8192`), temperature, concise mode, automatic sliding-window history pruning, and live tokens/second (`tok/s`) & TTFT metrics.
- **Specialized Coding Personas**:
  - 🛠️ **General Software Engineer**: Architecture design, feature development, problem solving.
  - 🛡️ **Bug & Security Hunter**: Audits code for vulnerabilities, race conditions, and edge cases.
  - ✨ **Refactor & Polish**: Clean Code, SOLID principles, algorithmic optimization (Big-O).
  - 🧪 **Unit Test Specialist**: Comprehensive test suites (PyTest, Jest, Go test, JUnit).
  - 📖 **Code Explainer**: Pedagogical step-by-step breakdown of complex algorithms.
- **Code-First UI**: Dark-mode IDE theme, syntax highlighting, one-click copy buttons, an expandable code snippet drawer, and inference settings controls.
- **Multiple Interfaces**:
  1. **Web Interface** (FastAPI + bundled Web UI at `http://localhost:8000`)
  2. **Zero-Dependency CLI** (`python3 cli.py` for terminal workflows)
  3. **Modular React + Vite Frontend** in `frontend/` (`http://localhost:5173`)

---

## 📋 Prerequisites

1. **Ollama**: Ensure Ollama is running on your machine:
   ```bash
   # Check if Ollama is running and list installed models
   ollama list
   ```
2. **Local Model**: If you haven't pulled a model yet:
   ```bash
   ollama run llama3.2
   ```
   *(You can also use coding models like `qwen2.5-coder:7b`, `deepseek-r1:8b`, `codellama`, etc. The assistant auto-detects installed models.)*

---

## 🚀 Quick Start (Web App)

Run the automated startup script:

```bash
cd /Users/vimalkumarsingh/ai-coding-agent
./start.sh
```

This will:
1. Create a Python virtual environment (`.venv`) if not present.
2. Install dependencies from `backend/requirements.txt`.
3. Start the FastAPI server and open **`http://localhost:8000`** in your browser.

### Manual Backend Launch:
```bash
cd /Users/vimalkumarsingh/ai-coding-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && python3 main.py
```

---

## 💻 Zero-Dependency Terminal CLI

For fast command-line coding help without opening a browser:

```bash
# Interactive chat session
python3 cli.py

# Switch persona mode
python3 cli.py --action review
python3 cli.py --action test
python3 cli.py --action refactor

# Analyze a local code file directly
python3 cli.py --file my_script.py --action review

# Single-command prompt
python3 cli.py --prompt "How do I implement rate limiting in FastAPI?"

# Custom model, context window, temperature, and concise output
python3 cli.py --model qwen2.5-coder:7b --context-window 16384 --temperature 0.1 --concise --prompt "Review this SQL query"

# Hide post-response speed telemetry
python3 cli.py --no-stream-speed --prompt "Explain Python GIL"
```

---

## 🎨 Frontend Development (Modular React + Vite)

Start the FastAPI backend on port `8000` (so Vite's `/api` proxy can reach it), then run the React dev server:

```bash
cd /Users/vimalkumarsingh/ai-coding-agent/frontend
npm install
npm run dev
```

- **Dev server**: `http://localhost:5173` (proxies `/api` requests to `http://localhost:8000`)
- **Production build**: `npm run build` (outputs to `frontend/dist/`)

---

## 🧪 Automated Tests

Run the backend and client test suite:

```bash
cd /Users/vimalkumarsingh/ai-coding-agent
source .venv/bin/activate

# Using pytest
pytest tests/ -v

# Or using Python's built-in unittest
PYTHONPATH=.venv/lib/python3.13/site-packages:. python3 -m unittest discover -s tests -v
```

---

## 📂 Project Structure

```
ai-coding-agent/
├── start.sh                        # 1-click backend startup script
├── cli.py                          # Zero-dependency interactive terminal assistant
├── README.md                       # Documentation
├── backend/
│   ├── main.py                     # FastAPI application, lifespan, & SSE endpoints
│   ├── ollama_client.py            # Pooled async Ollama client, TTL cache, & telemetry
│   ├── prompts.py                  # Shared system prompt personas & mode aliases
│   ├── context_utils.py            # Token estimation & sliding-window history pruning
│   ├── requirements.txt            # Python backend & test dependencies
│   └── static/
│       └── index.html              # Bundled single-file Web UI
├── frontend/                       # Modular React + Vite + Tailwind source
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.jsx
│       ├── index.css
│       ├── App.jsx                 # Top-level app composition
│       ├── constants/
│       │   └── modes.js            # Modes, languages, ctx & temperature presets
│       ├── hooks/
│       │   ├── useOllamaHealth.js  # Ollama connectivity & model polling hook
│       │   └── useChatStream.js    # SSE streaming, telemetry, & abort hook
│       └── components/
│           ├── Header.jsx          # Navbar, persona tabs, model & status controls
│           ├── ChatFeed.jsx        # Scrollable chat timeline & empty welcome card
│           ├── ChatMessage.jsx     # Message bubble, markdown, & tok/s footer
│           ├── MarkdownCodeBlock.jsx # Syntax-highlighted code block with copy button
│           ├── CodeDrawer.jsx      # Collapsible code snippet attachment drawer
│           └── ChatInput.jsx       # Prompt composer, ctx/temp selectors, send/stop
└── tests/
    ├── test_api.py                 # FastAPI endpoints, pruning, & disconnect tests
    └── test_ollama_client.py       # Model resolution, TTL cache, & streaming tests
```
