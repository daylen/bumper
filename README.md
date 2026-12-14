# Bumper

Ask questions about your iMessage history in natural language or browse the dashboard on macOS. View your top contacts, group chats, conversation history, gap alerts, AI-powered reply/reachout/gift suggestions, and relationship insights — all from your local iMessage database.

## Requirements

- macOS (reads from `~/Library/Messages/chat.db`)
- Python 3.11+
- Node.js 18+
- Full Disk Access granted to your terminal app (System Settings > Privacy & Security > Full Disk Access)
- [Anthropic API key](https://console.anthropic.com/) (optional, for dashboard suggestions and insights only)
- A ChatGPT account with Codex access for Ask Bumper

## Setup

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Sign in once from the backend directory. Open the printed URL and complete the browser flow. Bumper uses its own Codex home at `~/.bumper/codex` to keep its configuration and sessions separate from the desktop app.

```bash
.venv/bin/python ask_agent.py
```

For the optional Claude features, create a `backend/.env` file:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### 2. Frontend

```bash
cd frontend
npm install
```

## Running

Start both the backend and frontend in separate terminals:

```bash
# Terminal 1: Backend (port 8000)
cd backend
source .venv/bin/activate
uvicorn main:app --reload

# Terminal 2: Frontend (port 5173)
cd frontend
npm run dev
```

Open http://localhost:5173. For a single-server setup, run `npm run build` in frontend before starting Uvicorn, then open http://127.0.0.1:8000.

## Ask Bumper

Start with a question like “How many messages did I send each month this year?” Follow up with “Which month was busiest and why?” Expand SQL to inspect the queries, click a citation to read the original message, or select a saved chat to resume it. Shift+Enter adds a line break.

FastAPI starts the Python Codex SDK for each question and resumes a thread by its saved ID. The local MCP tool exposes read-only SQLite views of messages, contacts, participants, chats and attachment metadata. It limits each query to 150 rows and about 24,000 characters. Individual long fields are clipped. Very broad searches can be incomplete. Check the cited messages and filters before relying on an answer. This version supports Markdown tables and text, without image analysis or arbitrary code execution.

Run `.venv/bin/python -m unittest test_ask` from backend for synthetic database and API tests.

## Features

- **Top Friends** — ranked contacts by message count with configurable time ranges
- **Group Chats** — group conversation viewer with per-sender colors and participation stats
- **Gap Alerts** — flags contacts you're losing touch with based on messaging cadence
- **Suggest Reply / Reachout** — AI-generated message suggestions using 1:1 and group chat context
- **Suggest Gift** — AI-generated personalized gift ideas based on conversation history
- **Conversation Insights** — AI analysis of relationship dynamics and trajectory
- **Search** — find contacts by name, phone number, or email

## Architecture

- **Backend**: FastAPI + SQLite (reads iMessage DB read-only, separate app DB for auth/cache)
- **Frontend**: React + TypeScript + Tailwind CSS + Vite
- **AI**: OpenAI Codex SDK for Ask, Claude for dashboard features

## Privacy

Keep this single-user app bound to loopback. The local bearer token is fixed and does not protect against other processes on your Mac. Do not expose the server to a network.

Messages are read locally. Ask sends questions and SQL tool results, which can include sensitive message text, contact details and metadata, to Codex for processing. Questions, answers and SQL are stored in `backend/app.db`. Codex can retain session transcripts including tool outputs under `~/.bumper/codex`. Dashboard AI features send conversation excerpts to Anthropic. Avoid asking for secrets.
