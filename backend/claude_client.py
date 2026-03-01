import os
import time

import anthropic

from queries import conversation, recent_group_messages_for_handle, sibling_handle_ids


def _relative_time(ts: float) -> str:
    """Convert a unix timestamp to a human-readable relative time string."""
    now = time.time()
    diff = now - ts
    if diff < 60:
        return "just now"
    minutes = int(diff / 60)
    if minutes < 60:
        return f"{minutes}m ago"
    hours = int(minutes / 60)
    if hours < 24:
        return f"{hours}h ago"
    days = int(hours / 24)
    if days < 30:
        return f"{days}d ago"
    months = int(days / 30)
    if months < 12:
        return f"{months}mo ago"
    years = int(days / 365)
    return f"{years}y ago"


def suggest_reply(handle_id: int, reachout: bool = False) -> dict:
    messages = conversation(handle_id, limit=40)
    if not messages:
        return {"suggestion": "No messages found for this contact.", "debug_system_prompt": None, "debug_user_prompt": None}

    lines = []
    for m in messages:
        sender = "Me" if m["is_from_me"] else "Friend"
        text = m["text"] or "(attachment)"
        ts = _relative_time(m.get("timestamp", 0))
        lines.append(f"[{ts}] {sender}: {text}")

    convo_text = "\n".join(lines)

    # Fetch cross-chat context from shared group chats
    friend_handle_ids = set(sibling_handle_ids(handle_id))
    group_msgs = recent_group_messages_for_handle(handle_id, limit=20, friend_handle_ids=friend_handle_ids)
    group_context = ""
    if group_msgs:
        # Reverse to chronological order (query returns newest first)
        group_msgs.reverse()
        group_lines = []
        for gm in group_msgs:
            if gm["is_from_me"]:
                sender = "Me"
            elif gm.get("handle_id") and gm["handle_id"] in friend_handle_ids:
                sender = "Friend"
            else:
                sender = gm.get("sender_phone") or "Someone"
            group_name = gm.get("group_name") or "a group chat"
            ts = _relative_time(gm.get("timestamp", 0))
            group_lines.append(f"[{ts}] [{group_name}] {sender}: {gm['text']}")
        group_context = "\n\nRecent messages from shared group chats (Me = the user, Friend = the same friend from the 1:1 conversation above):\n" + "\n".join(group_lines)

    if reachout:
        last_ts = messages[-1].get("timestamp", 0)
        gap_days = int((time.time() - last_ts) / 86400)
        system_prompt = (
            "You are helping the user reach out to a friend they haven't talked to in a while via iMessage. "
            f"It has been about {gap_days} days since the last message. "
            "In the conversation transcript, lines starting with 'Me:' are what THE USER said, "
            "and lines starting with 'Friend:' are what THE FRIEND said. "
            "You are drafting a new message FROM the user TO the friend.\n\n"
            "Your goal is to suggest a HIGH-EFFORT message that makes it easy for the friend to say yes to something. "
            "Follow these principles:\n"
            "- Propose a CONCRETE plan: a specific activity, place, date/time window, or idea — not just 'we should hang out sometime.'\n"
            "- Draw on context from their past conversation to make the suggestion feel personal and relevant "
            "(e.g., a restaurant they mentioned, a hobby they share, a show they both watch, a trip they talked about).\n"
            "- Pay careful attention to WHO said what — don't ask the friend about something the USER experienced, "
            "and don't reference the friend's experiences as if they were the user's.\n"
            "- If no obvious plan fits, ask a specific, thoughtful question that shows genuine interest — "
            "reference something the FRIEND was working on, excited about, or going through.\n"
            "- AVOID generic openers like 'hey how are you', 'long time no talk', or 'we should catch up.' "
            "These are low-effort and easy to ignore.\n"
            "- Keep it casual and natural — this is a friend, not a business contact.\n"
            "- IMPORTANT: If the 1:1 conversation is short or lacks interesting hooks, LEAN HEAVILY on the shared group chat context. "
            "Infer shared interests, activities, or plans from the group chat (e.g., running, trips, events they're both part of). "
            "Reference something specific the friend said or did in the group chat as a natural conversation starter.\n"
            "Match the user's texting style (length, capitalization, emoji usage, tone). "
            "Output ONLY the suggested message text, nothing else."
        )
        user_prompt = (
            f"Here is my past conversation with this friend:\n\n{convo_text}"
            f"{group_context}\n\n"
            "Suggest a specific, actionable message I could send to reconnect with them."
        )
    else:
        system_prompt = (
            "You are helping the user draft a reply to a friend via iMessage. "
            "In the conversation transcript, lines starting with 'Me:' are what THE USER said, "
            "and lines starting with 'Friend:' are what THE FRIEND said. "
            "You are drafting a new message FROM the user TO the friend.\n"
            "Match the user's texting style (length, capitalization, emoji usage, tone). "
            "You may also have context from shared group chats — use it for inspiration but remember the reply is for the 1:1 conversation. "
            "Output ONLY the suggested reply text, nothing else."
        )
        user_prompt = (
            f"Here is my recent conversation with this friend:\n\n{convo_text}"
            f"{group_context}\n\n"
            "Suggest a reply I could send next."
        )

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return {
        "suggestion": response.content[0].text,
        "debug_system_prompt": system_prompt,
        "debug_user_prompt": user_prompt,
    }


def suggest_gift(handle_id: int) -> dict:
    messages = conversation(handle_id, limit=100)
    if not messages:
        return {"suggestion": "No messages found for this contact.", "debug_system_prompt": None, "debug_user_prompt": None}

    lines = []
    for m in messages:
        sender = "Me" if m["is_from_me"] else "Friend"
        text = m["text"] or "(attachment)"
        ts = _relative_time(m.get("timestamp", 0))
        lines.append(f"[{ts}] {sender}: {text}")

    convo_text = "\n".join(lines)

    # Fetch cross-chat context
    friend_handle_ids = set(sibling_handle_ids(handle_id))
    group_msgs = recent_group_messages_for_handle(handle_id, limit=20, friend_handle_ids=friend_handle_ids)
    group_context = ""
    if group_msgs:
        group_msgs.reverse()
        group_lines = []
        for gm in group_msgs:
            if gm["is_from_me"]:
                sender = "Me"
            elif gm.get("handle_id") and gm["handle_id"] in friend_handle_ids:
                sender = "Friend"
            else:
                sender = gm.get("sender_phone") or "Someone"
            group_name = gm.get("group_name") or "a group chat"
            ts = _relative_time(gm.get("timestamp", 0))
            group_lines.append(f"[{ts}] [{group_name}] {sender}: {gm['text']}")
        group_context = "\n\nRecent messages from shared group chats (Me = the user, Friend = the same friend from the 1:1 conversation above):\n" + "\n".join(group_lines)

    system_prompt = (
        "You are a thoughtful gift advisor. You're analyzing an iMessage conversation to suggest personalized gift ideas for the user's friend. "
        "In the conversation, 'Me' is the user and 'Friend' is the person they want to buy a gift for.\n\n"
        "Your goal is to suggest 3-5 specific, creative gift ideas based on clues from the conversation. "
        "Look for:\n"
        "- Hobbies, interests, and activities the friend mentions or participates in\n"
        "- Things the friend is excited about, wants, or complains about not having\n"
        "- Shared experiences or inside jokes that could inspire a meaningful gift\n"
        "- Lifestyle clues (runner, foodie, reader, gamer, traveler, etc.)\n"
        "- Specific brands, products, or places the friend has mentioned\n\n"
        "For each suggestion:\n"
        "- Be SPECIFIC (not 'a book' but 'a copy of [specific title] since they mentioned loving [genre/author]')\n"
        "- Explain WHY this gift would resonate based on what you found in the conversation\n"
        "- Include a rough price range\n"
        "- Mix practical and sentimental options\n\n"
        "Use markdown formatting with numbered list. Keep it concise but thoughtful."
    )
    user_prompt = (
        f"Here is my conversation history with this friend:\n\n{convo_text}"
        f"{group_context}\n\n"
        "Based on this conversation, what would be thoughtful gift ideas for this friend?"
    )

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return {
        "suggestion": response.content[0].text,
        "debug_system_prompt": system_prompt,
        "debug_user_prompt": user_prompt,
    }


def _get_cached_insights(handle_id: int) -> tuple[float, int, str] | None:
    from db import get_app_db
    db = get_app_db()
    row = db.execute(
        "SELECT last_ts, num_msgs, insights FROM insights_cache WHERE handle_id = ?",
        (handle_id,),
    ).fetchone()
    db.close()
    if row:
        return row["last_ts"], row["num_msgs"], row["insights"]
    return None


def _save_cached_insights(handle_id: int, last_ts: float, num_msgs: int, insights: str):
    from db import get_app_db
    db = get_app_db()
    db.execute(
        """INSERT INTO insights_cache (handle_id, last_ts, num_msgs, insights)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(handle_id) DO UPDATE SET last_ts=?, num_msgs=?, insights=?""",
        (handle_id, last_ts, num_msgs, insights, last_ts, num_msgs, insights),
    )
    db.commit()
    db.close()


def conversation_insights(handle_id: int, refresh: bool = False) -> tuple[str, bool]:
    """Return (insights_text, stale). If cached and fresh, returns immediately.
    If cached but stale (conversation changed), returns cached text with stale=True
    unless refresh=True, in which case it regenerates."""
    messages = conversation(handle_id, limit=50)
    if not messages:
        return "No messages found for this contact.", False

    last_ts = messages[-1].get("timestamp", 0)
    num_msgs = len(messages)

    cached = _get_cached_insights(handle_id)
    if cached:
        cached_ts, cached_num, cached_text = cached
        is_fresh = cached_ts == last_ts and cached_num == num_msgs
        if is_fresh:
            return cached_text, False
        if not refresh:
            return cached_text, True

    lines = []
    for m in messages:
        sender = "Me" if m["is_from_me"] else "Friend"
        text = m["text"] or "(attachment)"
        ts = _relative_time(m.get("timestamp", 0))
        lines.append(f"[{ts}] {sender}: {text}")

    convo_text = "\n".join(lines)

    system_prompt = (
        "You are analyzing an iMessage conversation between the user and a friend. "
        "Provide a concise but insightful analysis covering:\n"
        "1. **Vibe** — the overall tone and energy of the conversation\n"
        "2. **Trajectory** — where the relationship seems to be heading\n"
        "3. **Interest level** — how engaged each party seems (who initiates, response length/effort, enthusiasm)\n"
        "4. **Key insights** — any notable patterns, dynamics, or observations\n"
        "5. **Areas for improvement** — specific, actionable suggestions for the user to strengthen this friendship\n\n"
        "Be honest but tactful. Use a casual, friendly tone. Keep it to 1-2 short paragraphs per section. "
        "Use markdown headers for each section."
    )
    user_prompt = (
        f"Here is my conversation with this friend:\n\n{convo_text}\n\n"
        "Analyze this conversation and give me insights."
    )

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    result = response.content[0].text
    _save_cached_insights(handle_id, last_ts, num_msgs, result)
    return result, False
