import json
import logging
from contextlib import closing
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import ask_agent
from auth import get_current_user
from db import get_app_db, get_chat_db
from queries import _extract_attributed_body

router = APIRouter(prefix="/api/ask", dependencies=[Depends(get_current_user)])
active: set[str] = set()


def init_history():
    with closing(get_app_db()) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS ask_sessions (
                id TEXT PRIMARY KEY, thread TEXT NOT NULL, title TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ask_turns (
                id INTEGER PRIMARY KEY, session TEXT NOT NULL, question TEXT NOT NULL,
                answer TEXT NOT NULL, queries TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ask_history ON ask_turns(session, id);
        """)


@router.get("")
def sessions():
    with closing(get_app_db()) as db:
        return [dict(row) for row in db.execute("""
            SELECT s.id, s.title FROM ask_sessions s JOIN ask_turns t ON t.session=s.id
            GROUP BY s.id ORDER BY max(t.id) DESC
        """)]


@router.get("/history/{session}")
def history(session: str):
    with closing(get_app_db()) as db:
        return [dict(question=q, answer=a, queries=json.loads(sql)) for q, a, sql in db.execute(
            "SELECT question,answer,queries FROM ask_turns WHERE session=? ORDER BY id", (session,)
        )]


@router.get("/message/{message_id}")
def citation(message_id: int):
    with closing(get_chat_db()) as db:
        row = db.execute("""
            SELECT text, attributedBody, is_from_me, handle.id AS sender,
                   datetime(date/1000000000+978307200,'unixepoch','localtime') AS sent
            FROM message LEFT JOIN handle ON handle.ROWID=message.handle_id
            WHERE message.ROWID=?
        """, (message_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Message unavailable")
        return dict(sender="Me" if row["is_from_me"] else row["sender"],
                    body=row["text"] or _extract_attributed_body(row["attributedBody"]),
                    sent=row["sent"])


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=16000)
    session: str | None = None


def line(event):
    return json.dumps(event) + "\n"


@router.post("")
async def ask(request: Question):
    question = request.question.strip()
    if not question:
        raise HTTPException(400, "Enter a question")
    session = request.session or uuid4().hex
    thread = None
    if request.session:
        with closing(get_app_db()) as db:
            row = db.execute("SELECT thread FROM ask_sessions WHERE id=?", (session,)).fetchone()
            if not row:
                raise HTTPException(404, "Conversation unavailable")
            thread = row["thread"]

    async def stream():
        if session in active:
            yield line({"error": "This conversation already has a question running."})
            return
        active.add(session)
        queries = []
        try:
            yield line({"status": "Connecting to Codex"})
            async for event in ask_agent.run(question, thread):
                if event.get("sql"):
                    queries.append(event["sql"])
                if "answer" in event:
                    with closing(get_app_db()) as db, db:
                        db.execute("INSERT OR IGNORE INTO ask_sessions VALUES (?,?,?)",
                                   (session, event.pop("thread"), question[:80]))
                        db.execute("INSERT INTO ask_turns(session,question,answer,queries) VALUES (?,?,?,?)",
                                   (session, question, event["answer"], json.dumps(queries)))
                    event["session"] = session
                yield line(event)
        except TimeoutError:
            yield line({"error": "Codex timed out. Try a narrower question."})
        except Exception as exc:
            logging.error("Ask failed (%s)", type(exc).__name__)
            yield line({"error": "Couldn’t run Codex. Check your connection and Bumper sign-in."})
        finally:
            active.discard(session)

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
