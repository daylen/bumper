# Bumper

A personal iMessage analytics dashboard for macOS. View your top contacts, group chats, conversation history, gap alerts, AI-powered reply/reachout/gift suggestions, and relationship insights — all from your local iMessage database.

## Requirements

- macOS (reads from `~/Library/Messages/chat.db`)
- Python 3.11+
- Node.js 18+
- Full Disk Access granted to your terminal app (System Settings > Privacy & Security > Full Disk Access)
- [Anthropic API key](https://console.anthropic.com/) (for AI features)

## Setup

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `backend/.env` file:

```
ANTHROPIC_API_KEY=sk-ant-...
JWT_SECRET=any-random-secret-string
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

Open http://localhost:5173. On first visit you'll create an account (single-user, stored locally).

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
- **AI**: Claude via Anthropic API

## Privacy

All data stays on your machine. The app reads your local iMessage database in read-only mode. The only external calls are to the Anthropic API for AI features, which sends conversation snippets for processing.
