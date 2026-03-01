from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from auth import get_current_user, register_user, login_user, create_token
from cadence import detect_gaps
from contacts import build_contact_map, build_handle_groups
from claude_client import suggest_reply, suggest_gift, conversation_insights, _get_cached_insights
from db import init_app_db
from models import (
    AuthRequest,
    CachedInsightsResponse,
    ContactStats,
    Friend,
    GapAlert,
    GroupChat,
    GroupChatStats,
    GroupMessage,
    InsightsResponse,
    Message,
    ReplyResponse,
    TokenResponse,
)
from queries import (
    contact_stats,
    conversation,
    group_chat_participants,
    group_chat_stats,
    group_chats_raw,
    group_conversation,
    last_message_info,
    search_contacts,
    sibling_handle_ids,
    top_friends_raw,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_app_db()
    yield


app = FastAPI(title="Bumper", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Auth ---


@app.post("/api/auth/register", response_model=TokenResponse)
def api_register(body: AuthRequest):
    register_user(body.username, body.password)
    token = create_token(body.username)
    return TokenResponse(access_token=token)


@app.post("/api/auth/login", response_model=TokenResponse)
def api_login(body: AuthRequest):
    token = login_user(body.username, body.password)
    return TokenResponse(access_token=token)


# --- Search ---


@app.get("/api/search")
def api_search(
    q: str = Query("", min_length=1),
    _user: str = Depends(get_current_user),
):
    # Search by phone/email in the DB
    raw = search_contacts(q, limit=50)
    contact_map = build_contact_map([r["phone_or_email"] for r in raw])

    # Also search by resolved display name across all handles
    from queries import all_handles_with_counts
    all_contacts = all_handles_with_counts()
    full_map = build_contact_map([c["phone_or_email"] for c in all_contacts])

    seen_ids: set[int] = set()
    results: list[dict] = []

    # First: direct phone/email matches
    for r in raw:
        name = contact_map.get(r["phone_or_email"])
        r["display_name"] = name
        seen_ids.add(r["handle_id"])
        results.append(r)

    # Second: display name matches
    q_lower = q.lower()
    for c in all_contacts:
        if c["handle_id"] in seen_ids:
            continue
        name = full_map.get(c["phone_or_email"])
        if name and q_lower in name.lower():
            seen_ids.add(c["handle_id"])
            results.append({
                "handle_id": c["handle_id"],
                "phone_or_email": c["phone_or_email"],
                "message_count": c["msg_count"],
                "display_name": name,
            })

    # Sort by message count, return top 10
    results.sort(key=lambda r: r["message_count"], reverse=True)
    return results[:10]


# --- Friends ---


@app.get("/api/friends/top", response_model=list[Friend])
def api_top_friends(
    range: str = Query("30d"),
    limit: int = Query(20),
    _user: str = Depends(get_current_user),
):
    raw = top_friends_raw(range, limit=200)
    groups = build_handle_groups(raw)
    merged = []
    for group in groups:
        # Pick the handle with the most messages as primary
        primary = max(group, key=lambda h: h["message_count"])
        total = sum(h["message_count"] for h in group)
        merged.append({
            "handle_id": primary["handle_id"],
            "phone_or_email": primary["phone_or_email"],
            "message_count": total,
            "display_name": primary.get("_resolved_name"),
        })
    merged.sort(key=lambda f: f["message_count"], reverse=True)
    result = merged[:limit]
    for f in result:
        hids = sibling_handle_ids(f["handle_id"])
        from_me, ts = last_message_info(hids)
        f["last_message_from_me"] = from_me
        f["last_message_timestamp"] = ts
    return result


@app.get("/api/friends/gaps", response_model=list[GapAlert])
def api_gaps(_user: str = Depends(get_current_user)):
    gaps = detect_gaps()
    contact_map = build_contact_map([g.phone_or_email for g in gaps])
    for g in gaps:
        g.display_name = contact_map.get(g.phone_or_email)
    return gaps


@app.get("/api/friends/{handle_id}/conversation", response_model=list[Message])
def api_conversation(
    handle_id: int,
    limit: int = Query(50),
    _user: str = Depends(get_current_user),
):
    return conversation(handle_id, limit)


ATTACHMENTS_ROOT = Path.home() / "Library" / "Messages" / "Attachments"


@app.get("/api/attachments/{attachment_id}")
def api_attachment(attachment_id: int, _user: str = Depends(get_current_user)):
    from fastapi import HTTPException
    from queries import get_chat_db
    db = get_chat_db()
    row = db.execute("SELECT filename, mime_type FROM attachment WHERE ROWID = ?", (attachment_id,)).fetchone()
    db.close()
    if not row or not row["filename"]:
        raise HTTPException(status_code=404, detail="Attachment not found")
    filepath = Path(row["filename"].replace("~", str(Path.home()))).resolve()
    # Ensure the resolved path is within the iMessage Attachments directory
    if not filepath.is_relative_to(ATTACHMENTS_ROOT):
        raise HTTPException(status_code=403, detail="Access denied")
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(filepath, media_type=row["mime_type"] or "application/octet-stream")


@app.get("/api/friends/{handle_id}/stats", response_model=ContactStats)
def api_stats(handle_id: int, _user: str = Depends(get_current_user)):
    result = contact_stats(handle_id)
    if result is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Contact not found")
    contact_map = build_contact_map([result["phone_or_email"]])
    result["display_name"] = contact_map.get(result["phone_or_email"])
    return result


@app.post("/api/friends/{handle_id}/suggest-reply", response_model=ReplyResponse)
def api_suggest_reply(handle_id: int, reachout: bool = Query(False), _user: str = Depends(get_current_user)):
    result = suggest_reply(handle_id, reachout=reachout)
    return ReplyResponse(**result)


@app.post("/api/friends/{handle_id}/suggest-gift", response_model=ReplyResponse)
def api_suggest_gift(handle_id: int, _user: str = Depends(get_current_user)):
    result = suggest_gift(handle_id)
    return ReplyResponse(**result)


@app.get("/api/friends/{handle_id}/insights", response_model=CachedInsightsResponse)
def api_cached_insights(handle_id: int, _user: str = Depends(get_current_user)):
    cached = _get_cached_insights(handle_id)
    if not cached:
        return CachedInsightsResponse(insights=None, stale=False)
    cached_ts, cached_num, cached_text = cached
    # Check staleness against current conversation
    msgs = conversation(handle_id, limit=50)
    if msgs:
        last_ts = msgs[-1].get("timestamp", 0)
        num_msgs = len(msgs)
        is_stale = cached_ts != last_ts or cached_num != num_msgs
    else:
        is_stale = True
    return CachedInsightsResponse(insights=cached_text, stale=is_stale)


@app.post("/api/friends/{handle_id}/insights", response_model=InsightsResponse)
def api_insights(
    handle_id: int,
    refresh: bool = Query(False),
    _user: str = Depends(get_current_user),
):
    text, stale = conversation_insights(handle_id, refresh=refresh)
    return InsightsResponse(insights=text, stale=stale)


# --- Group Chats ---


@app.get("/api/groups", response_model=list[GroupChat])
def api_groups(
    range: str = Query("30d"),
    limit: int = Query(20),
    _user: str = Depends(get_current_user),
):
    raw = group_chats_raw(range, limit)
    return raw


@app.get("/api/groups/{chat_id}/conversation", response_model=list[GroupMessage])
def api_group_conversation(
    chat_id: int,
    limit: int = Query(50),
    _user: str = Depends(get_current_user),
):
    messages = group_conversation(chat_id, limit)
    # Resolve sender names
    participants = group_chat_participants(chat_id)
    phones = [p["phone_or_email"] for p in participants]
    contact_map = build_contact_map(phones)
    handle_to_name: dict[int, str] = {}
    for p in participants:
        name = contact_map.get(p["phone_or_email"], p["phone_or_email"])
        handle_to_name[p["handle_id"]] = name

    for m in messages:
        if not m["is_from_me"] and m.get("handle_id"):
            m["sender_name"] = handle_to_name.get(m["handle_id"])
        elif m["is_from_me"]:
            m["sender_name"] = "Me"
    return messages


@app.get("/api/groups/{chat_id}/stats", response_model=GroupChatStats)
def api_group_stats(
    chat_id: int,
    _user: str = Depends(get_current_user),
):
    result = group_chat_stats(chat_id)
    if result is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Group chat not found")
    # Resolve participant display names
    phones = [p["phone_or_email"] for p in result["participants"] if p["phone_or_email"]]
    contact_map = build_contact_map(phones)
    for p in result["participants"]:
        if p["phone_or_email"]:
            p["display_name"] = contact_map.get(p["phone_or_email"])
    return result


# --- Static file serving for production ---

FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        file_path = FRONTEND_DIST / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIST / "index.html")
