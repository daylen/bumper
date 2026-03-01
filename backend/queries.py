from db import get_chat_db

# iMessage stores dates as nanoseconds since 2001-01-01
IMESSAGE_EPOCH_OFFSET = 978_307_200
DATE_CONV = f"date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}"

# Filter out business/service handles: short codes, Apple Business Chat, etc.
HANDLE_FILTER = """
    AND handle.id NOT LIKE 'urn:biz:%'
    AND handle.id NOT LIKE '#%'
    AND NOT (handle.id NOT LIKE '%@%' AND handle.id NOT LIKE '+%'
             AND length(handle.id) <= 6)
"""


def _extract_attributed_body(blob: bytes | None) -> str | None:
    """Extract plain text from an NSArchived attributedBody blob.

    The typedstream format stores the string after a '+' byte followed by
    a length (single byte, or multi-byte for longer strings) then UTF-8 text.
    """
    if not blob:
        return None
    try:
        marker = ord("+")
        idx = blob.find(b"NSString")
        if idx == -1:
            return None
        # Find the '+' byte after NSString
        plus = blob.find(bytes([marker]), idx)
        if plus == -1:
            return None
        pos = plus + 1
        # Read length: if the first byte has high bit set, it's a multi-byte
        # length (first byte & 0x7f = number of following length bytes).
        length_byte = blob[pos]
        pos += 1
        if length_byte & 0x80:
            # Multi-byte length: low bits + 1 = number of following length bytes
            num_bytes = (length_byte & 0x7F) + 1
            length = int.from_bytes(blob[pos : pos + num_bytes], "little")
            pos += num_bytes
        else:
            length = length_byte
        text = blob[pos : pos + length].decode("utf-8")
        return text if text else None
    except Exception:
        return None


def _range_to_imessage_date(range_str: str) -> int | None:
    """Convert a range string like '30d' to an iMessage date threshold."""
    import time

    now = time.time()
    if range_str == "all":
        return None
    mapping = {"7d": 7, "30d": 30, "90d": 90, "365d": 365, "730d": 730}
    days = mapping.get(range_str)
    if days is None:
        return None
    threshold_unix = now - days * 86400
    return int((threshold_unix - IMESSAGE_EPOCH_OFFSET) * 1_000_000_000)


def search_contacts(query: str, limit: int = 10) -> list[dict]:
    """Search handles by phone/email, returning handle_id + phone_or_email."""
    db = get_chat_db()
    sql = f"""
        SELECT handle.ROWID as handle_id, handle.id as phone_or_email,
               COUNT(*) as message_count
        FROM handle
        JOIN message ON message.handle_id = handle.ROWID
        WHERE cache_roomnames IS NULL
          {HANDLE_FILTER}
          AND handle.id LIKE ?
        GROUP BY handle.ROWID
        HAVING message_count >= 1
        ORDER BY message_count DESC
        LIMIT ?
    """
    rows = db.execute(sql, (f"%{query}%", limit)).fetchall()
    db.close()
    return [dict(r) for r in rows]


def top_friends_raw(range_str: str = "30d", limit: int = 200) -> list[dict]:
    """Get per-handle message counts (unmerged). Returns more rows than needed
    so that the caller can merge handles and then trim to the desired limit."""
    db = get_chat_db()
    threshold = _range_to_imessage_date(range_str)

    where = "WHERE cache_roomnames IS NULL"
    params: list = []
    if threshold is not None:
        where += " AND message.date > ?"
        params.append(threshold)

    sql = f"""
        SELECT
            handle.ROWID as handle_id,
            handle.id as phone_or_email,
            COUNT(*) as message_count
        FROM message
        JOIN handle ON message.handle_id = handle.ROWID
        {where}
        {HANDLE_FILTER}
        GROUP BY handle.ROWID
        ORDER BY message_count DESC
        LIMIT ?
    """
    params.append(limit)
    rows = db.execute(sql, params).fetchall()
    db.close()
    return [dict(r) for r in rows]


from functools import lru_cache


@lru_cache(maxsize=256)
def sibling_handle_ids(handle_id: int) -> tuple[int, ...]:
    """Find all handle IDs that belong to the same contact as handle_id."""
    from contacts import build_contact_map
    db = get_chat_db()
    row = db.execute("SELECT id FROM handle WHERE ROWID = ?", (handle_id,)).fetchone()
    if not row:
        db.close()
        return (handle_id,)
    phone_or_email = row["id"]
    contact_map = build_contact_map([phone_or_email])
    name = contact_map.get(phone_or_email)
    if not name:
        db.close()
        return (handle_id,)

    # Get all handles, resolve them, find matches
    all_handles = db.execute("SELECT ROWID, id FROM handle").fetchall()
    db.close()
    all_phones = [h["id"] for h in all_handles]
    full_map = build_contact_map(all_phones)
    return tuple(h["ROWID"] for h in all_handles if full_map.get(h["id"]) == name)


def _placeholders(n: int) -> str:
    return ",".join("?" * n)


def last_message_info(handle_ids: tuple[int, ...]) -> tuple[bool | None, float | None]:
    """Return (is_from_me, unix_timestamp) for the most recent message."""
    db = get_chat_db()
    chat_ids = _chat_ids_for_handles(db, handle_ids)
    if not chat_ids:
        db.close()
        return None, None
    sql = f"""
        SELECT m.is_from_me, (m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as timestamp
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL)
          AND m.item_type = 0
        ORDER BY m.date DESC
        LIMIT 1
    """
    row = db.execute(sql, chat_ids).fetchone()
    db.close()
    if row is None:
        return None, None
    return bool(row["is_from_me"]), row["timestamp"]


def _chat_ids_for_handles(db, handle_ids: tuple[int, ...]) -> list[int]:
    """Find 1:1 chat IDs associated with the given handle IDs."""
    sql = f"""
        SELECT DISTINCT c.ROWID
        FROM chat c
        JOIN chat_handle_join chj ON chj.chat_id = c.ROWID
        WHERE chj.handle_id IN ({_placeholders(len(handle_ids))})
          AND c.style = 45
    """
    rows = db.execute(sql, handle_ids).fetchall()
    # style=45 is 1:1 chat; fall back to chat_message_join if no results
    if not rows:
        sql = f"""
            SELECT DISTINCT cmj.chat_id
            FROM chat_message_join cmj
            JOIN message m ON m.ROWID = cmj.message_id
            WHERE m.handle_id IN ({_placeholders(len(handle_ids))})
        """
        rows = db.execute(sql, handle_ids).fetchall()
    return [r[0] for r in rows]


REACTION_MAP = {
    2000: "\u2764\ufe0f",  # Loved ❤️
    2001: "\U0001f44d",    # Liked 👍
    2002: "\U0001f44e",    # Disliked 👎
    2003: "\U0001f602",    # Laughed 😂
    2004: "\u2757\u2757",  # Emphasized ❗❗
    2005: "\u2753",        # Questioned ❓
}


def conversation(handle_id: int, limit: int = 50) -> list[dict]:
    handle_ids = sibling_handle_ids(handle_id)
    db = get_chat_db()
    chat_ids = _chat_ids_for_handles(db, handle_ids)
    if not chat_ids:
        db.close()
        return []

    # Fetch regular messages with optional attachment info
    sql = f"""
        SELECT
            m.ROWID as msg_rowid,
            m.guid,
            m.text,
            m.attributedBody,
            m.is_from_me,
            (m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as timestamp,
            a.ROWID as attachment_id,
            a.mime_type,
            a.transfer_name
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        LEFT JOIN message_attachment_join maj ON maj.message_id = m.ROWID
        LEFT JOIN attachment a ON a.ROWID = maj.attachment_id
        WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
          AND m.item_type = 0
          AND m.associated_message_type = 0
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL
               OR a.ROWID IS NOT NULL)
        ORDER BY m.date DESC
        LIMIT ?
    """
    rows = db.execute(sql, (*chat_ids, limit)).fetchall()

    # Deduplicate: a message with multiple attachments can appear multiple times
    seen_rowids: set[int] = set()
    deduped = []
    attachments_by_rowid: dict[int, list[dict]] = {}
    for r in rows:
        rid = r["msg_rowid"]
        if r["attachment_id"]:
            attachments_by_rowid.setdefault(rid, []).append({
                "id": r["attachment_id"],
                "mime_type": r["mime_type"],
                "name": r["transfer_name"],
            })
        if rid not in seen_rowids:
            seen_rowids.add(rid)
            deduped.append(r)
    rows = deduped

    # Collect guids to look up reactions
    guids = [r["guid"] for r in rows]
    guid_set = set(guids)

    # Fetch reactions targeting these messages
    # Reaction guid format: "p:0/<target_guid>" or "bp:<target_guid>"
    reactions_by_guid: dict[str, list[dict]] = {}
    if guid_set:
        react_sql = f"""
            SELECT m.associated_message_guid, m.associated_message_type, m.is_from_me
            FROM message m
            JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
            WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
              AND m.associated_message_type BETWEEN 2000 AND 2005
        """
        react_rows = db.execute(react_sql, chat_ids).fetchall()
        for rr in react_rows:
            raw_guid = rr["associated_message_guid"] or ""
            # Extract target guid: strip "p:0/", "bp:", etc.
            target_guid = raw_guid.split("/")[-1] if "/" in raw_guid else raw_guid
            if target_guid in guid_set:
                emoji = REACTION_MAP.get(rr["associated_message_type"], "")
                if emoji:
                    reactions_by_guid.setdefault(target_guid, []).append({
                        "emoji": emoji,
                        "from_me": bool(rr["is_from_me"]),
                    })

    db.close()

    results = []
    for r in reversed(rows):
        d = dict(r)
        if not d["text"]:
            d["text"] = _extract_attributed_body(d.get("attributedBody"))
        d.pop("attributedBody", None)
        # Attach reactions
        msg_reactions = reactions_by_guid.get(d["guid"], [])
        if msg_reactions:
            d["reactions"] = msg_reactions
        # Attach attachment info
        msg_attachments = attachments_by_rowid.get(d["msg_rowid"], [])
        if msg_attachments:
            d["attachments"] = msg_attachments
        d.pop("guid", None)
        d.pop("msg_rowid", None)
        d.pop("attachment_id", None)
        d.pop("mime_type", None)
        d.pop("transfer_name", None)
        results.append(d)
    return results


def contact_stats(handle_id: int) -> dict | None:
    handle_ids = sibling_handle_ids(handle_id)
    db = get_chat_db()
    chat_ids = _chat_ids_for_handles(db, handle_ids)
    if not chat_ids:
        db.close()
        return None
    sql = f"""
        SELECT
            COUNT(*) as total_messages,
            SUM(m.is_from_me) as sent,
            COUNT(*) - SUM(m.is_from_me) as received,
            MIN(m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as first_message,
            MAX(m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as last_message
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
    """
    row = db.execute(sql, chat_ids).fetchone()
    if not row or row["total_messages"] == 0:
        db.close()
        return None
    h_row = db.execute("SELECT id FROM handle WHERE ROWID = ?", (handle_id,)).fetchone()
    db.close()
    result = dict(row)
    result["handle_id"] = handle_id
    result["phone_or_email"] = h_row["id"] if h_row else str(handle_id)
    return result


def received_timestamps_multi(handle_ids: list[int], limit: int = 500) -> list[float]:
    """Get timestamps of received messages across multiple handle IDs."""
    db = get_chat_db()
    sql = f"""
        SELECT ({DATE_CONV}) as ts
        FROM message
        WHERE handle_id IN ({_placeholders(len(handle_ids))}) AND is_from_me = 0
              AND cache_roomnames IS NULL
        ORDER BY date DESC
        LIMIT ?
    """
    rows = db.execute(sql, (*handle_ids, limit)).fetchall()
    db.close()
    return [r["ts"] for r in rows]


def active_contacts_90d() -> list[dict]:
    """Get contacts with 10+ messages in the last 90 days."""
    import time

    threshold_unix = time.time() - 90 * 86400
    threshold_imsg = int((threshold_unix - IMESSAGE_EPOCH_OFFSET) * 1_000_000_000)

    db = get_chat_db()
    sql = """
        SELECT
            handle.ROWID as handle_id,
            handle.id as phone_or_email,
            COUNT(*) as msg_count
        FROM message
        JOIN handle ON message.handle_id = handle.ROWID
        WHERE message.date > ? AND cache_roomnames IS NULL
        GROUP BY handle.ROWID
        HAVING msg_count >= 10
    """
    rows = db.execute(sql, (threshold_imsg,)).fetchall()
    db.close()
    return [dict(r) for r in rows]


def active_contacts_alltime() -> list[dict]:
    """Get contacts with 20+ total messages (1:1 only)."""
    db = get_chat_db()
    sql = f"""
        SELECT
            handle.ROWID as handle_id,
            handle.id as phone_or_email,
            COUNT(*) as msg_count
        FROM message
        JOIN handle ON message.handle_id = handle.ROWID
        WHERE cache_roomnames IS NULL
        {HANDLE_FILTER}
        GROUP BY handle.ROWID
        HAVING msg_count >= 20
    """
    rows = db.execute(sql).fetchall()
    db.close()
    return [dict(r) for r in rows]


def all_handles_with_counts() -> list[dict]:
    """Get all handles with their message counts (no minimum). Used for search."""
    db = get_chat_db()
    sql = f"""
        SELECT
            handle.ROWID as handle_id,
            handle.id as phone_or_email,
            COUNT(*) as msg_count
        FROM handle
        LEFT JOIN message ON message.handle_id = handle.ROWID
            AND cache_roomnames IS NULL
        WHERE 1=1
        {HANDLE_FILTER}
        GROUP BY handle.ROWID
    """
    rows = db.execute(sql).fetchall()
    db.close()
    return [dict(r) for r in rows]


# --- Group chat queries ---


def group_chats_raw(range_str: str = "30d", limit: int = 20) -> list[dict]:
    """List group chats with message counts and participation info."""
    db = get_chat_db()
    threshold = _range_to_imessage_date(range_str)

    where_date = ""
    params: list = []
    if threshold is not None:
        where_date = "AND m.date > ?"
        params.append(threshold)

    sql = f"""
        SELECT
            c.ROWID as chat_id,
            c.display_name,
            c.chat_identifier,
            COUNT(*) as total_messages,
            SUM(m.is_from_me) as sent_by_me,
            MAX(m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as last_message_timestamp
        FROM chat c
        JOIN chat_message_join cmj ON cmj.chat_id = c.ROWID
        JOIN message m ON m.ROWID = cmj.message_id
        WHERE c.style = 43
          {where_date}
        GROUP BY c.ROWID
        ORDER BY total_messages DESC
        LIMIT ?
    """
    params.append(limit)
    rows = db.execute(sql, params).fetchall()
    db.close()
    return [dict(r) for r in rows]


def group_chat_participants(chat_id: int) -> list[dict]:
    """Return handle_id + phone_or_email for each participant in a group chat."""
    db = get_chat_db()
    sql = """
        SELECT h.ROWID as handle_id, h.id as phone_or_email
        FROM chat_handle_join chj
        JOIN handle h ON h.ROWID = chj.handle_id
        WHERE chj.chat_id = ?
    """
    rows = db.execute(sql, (chat_id,)).fetchall()
    db.close()
    return [dict(r) for r in rows]


def group_conversation(chat_id: int, limit: int = 50) -> list[dict]:
    """Like conversation() but keyed by chat_id. Includes handle_id for sender attribution."""
    db = get_chat_db()

    sql = f"""
        SELECT
            m.ROWID as msg_rowid,
            m.guid,
            m.text,
            m.attributedBody,
            m.is_from_me,
            m.handle_id,
            (m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as timestamp,
            a.ROWID as attachment_id,
            a.mime_type,
            a.transfer_name
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        LEFT JOIN message_attachment_join maj ON maj.message_id = m.ROWID
        LEFT JOIN attachment a ON a.ROWID = maj.attachment_id
        WHERE cmj.chat_id = ?
          AND m.item_type = 0
          AND m.associated_message_type = 0
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL
               OR a.ROWID IS NOT NULL)
        ORDER BY m.date DESC
        LIMIT ?
    """
    rows = db.execute(sql, (chat_id, limit)).fetchall()

    # Deduplicate (message with multiple attachments)
    seen_rowids: set[int] = set()
    deduped = []
    attachments_by_rowid: dict[int, list[dict]] = {}
    for r in rows:
        rid = r["msg_rowid"]
        if r["attachment_id"]:
            attachments_by_rowid.setdefault(rid, []).append({
                "id": r["attachment_id"],
                "mime_type": r["mime_type"],
                "name": r["transfer_name"],
            })
        if rid not in seen_rowids:
            seen_rowids.add(rid)
            deduped.append(r)
    rows = deduped

    # Fetch reactions
    guids = [r["guid"] for r in rows]
    guid_set = set(guids)
    reactions_by_guid: dict[str, list[dict]] = {}
    if guid_set:
        react_sql = f"""
            SELECT m.associated_message_guid, m.associated_message_type, m.is_from_me
            FROM message m
            JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
            WHERE cmj.chat_id = ?
              AND m.associated_message_type BETWEEN 2000 AND 2005
        """
        react_rows = db.execute(react_sql, (chat_id,)).fetchall()
        for rr in react_rows:
            raw_guid = rr["associated_message_guid"] or ""
            target_guid = raw_guid.split("/")[-1] if "/" in raw_guid else raw_guid
            if target_guid in guid_set:
                emoji = REACTION_MAP.get(rr["associated_message_type"], "")
                if emoji:
                    reactions_by_guid.setdefault(target_guid, []).append({
                        "emoji": emoji,
                        "from_me": bool(rr["is_from_me"]),
                    })

    db.close()

    results = []
    for r in reversed(rows):
        d = dict(r)
        if not d["text"]:
            d["text"] = _extract_attributed_body(d.get("attributedBody"))
        d.pop("attributedBody", None)
        msg_reactions = reactions_by_guid.get(d["guid"], [])
        if msg_reactions:
            d["reactions"] = msg_reactions
        msg_attachments = attachments_by_rowid.get(d["msg_rowid"], [])
        if msg_attachments:
            d["attachments"] = msg_attachments
        d.pop("guid", None)
        d.pop("msg_rowid", None)
        d.pop("attachment_id", None)
        d.pop("mime_type", None)
        d.pop("transfer_name", None)
        results.append(d)
    return results


def group_chat_stats(chat_id: int) -> dict | None:
    """Total messages, sent_by_me, first/last timestamps, per-participant message counts."""
    db = get_chat_db()
    sql = f"""
        SELECT
            COUNT(*) as total_messages,
            SUM(m.is_from_me) as sent_by_me,
            MIN(m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as first_message,
            MAX(m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as last_message
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        WHERE cmj.chat_id = ?
    """
    row = db.execute(sql, (chat_id,)).fetchone()
    if not row or row["total_messages"] == 0:
        db.close()
        return None

    # Per-participant breakdown
    participant_sql = f"""
        SELECT
            m.handle_id,
            h.id as phone_or_email,
            COUNT(*) as message_count
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        LEFT JOIN handle h ON h.ROWID = m.handle_id
        WHERE cmj.chat_id = ? AND m.is_from_me = 0
        GROUP BY m.handle_id
        ORDER BY message_count DESC
    """
    participant_rows = db.execute(participant_sql, (chat_id,)).fetchall()

    # Get chat display name
    chat_row = db.execute(
        "SELECT display_name, chat_identifier FROM chat WHERE ROWID = ?", (chat_id,)
    ).fetchone()
    db.close()

    result = dict(row)
    result["chat_id"] = chat_id
    result["display_name"] = chat_row["display_name"] if chat_row else None
    result["chat_identifier"] = chat_row["chat_identifier"] if chat_row else None
    result["participants"] = [dict(p) for p in participant_rows]
    return result


def group_chats_for_handle(handle_id: int) -> list[int]:
    """Find group chat IDs containing a handle (via chat_handle_join + style=43)."""
    hids = sibling_handle_ids(handle_id)
    db = get_chat_db()
    sql = f"""
        SELECT DISTINCT c.ROWID
        FROM chat c
        JOIN chat_handle_join chj ON chj.chat_id = c.ROWID
        WHERE chj.handle_id IN ({_placeholders(len(hids))})
          AND c.style = 43
    """
    rows = db.execute(sql, hids).fetchall()
    db.close()
    return [r[0] for r in rows]


def _group_messages_query(db, chat_ids: list[int], limit: int, extra_where: str = "", extra_params: tuple = ()) -> list[dict]:
    """Shared helper for fetching group messages."""
    sql = f"""
        SELECT
            m.text,
            m.attributedBody,
            m.is_from_me,
            m.handle_id,
            m.date as raw_date,
            h.id as sender_phone,
            c.display_name as group_name,
            (m.date / 1000000000 + {IMESSAGE_EPOCH_OFFSET}) as timestamp
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        JOIN chat c ON c.ROWID = cmj.chat_id
        LEFT JOIN handle h ON h.ROWID = m.handle_id
        WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
          AND m.item_type = 0
          AND m.associated_message_type = 0
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL)
          {extra_where}
        ORDER BY m.date DESC
        LIMIT ?
    """
    rows = db.execute(sql, (*chat_ids, *extra_params, limit)).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        if not d["text"]:
            d["text"] = _extract_attributed_body(d.get("attributedBody"))
        d.pop("attributedBody", None)
        d.pop("raw_date", None)
        if d["text"]:
            results.append(d)
    return results


def recent_group_messages_for_handle(handle_id: int, limit: int = 20, friend_handle_ids: set[int] | None = None) -> list[dict]:
    """Get recent messages from group chats containing this handle.

    If friend_handle_ids is provided and the friend hasn't spoken in the most
    recent messages, fetches an additional window around the friend's most
    recent participation and merges the results.
    """
    chat_ids = group_chats_for_handle(handle_id)
    if not chat_ids:
        return []

    db = get_chat_db()
    recent = _group_messages_query(db, chat_ids, limit)

    if friend_handle_ids is None:
        db.close()
        return recent

    # Check if the friend spoke in the recent batch
    friend_in_recent = any(
        not m["is_from_me"] and m.get("handle_id") in friend_handle_ids
        for m in recent
    )

    if friend_in_recent:
        db.close()
        return recent

    # Friend didn't speak recently — find their most recent message timestamp
    friend_hids = tuple(friend_handle_ids)
    ts_sql = f"""
        SELECT MAX(m.date) as last_date
        FROM message m
        JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
        WHERE cmj.chat_id IN ({_placeholders(len(chat_ids))})
          AND m.handle_id IN ({_placeholders(len(friend_hids))})
          AND m.item_type = 0
          AND m.associated_message_type = 0
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL)
    """
    row = db.execute(ts_sql, (*chat_ids, *friend_hids)).fetchone()
    if not row or row["last_date"] is None:
        db.close()
        return recent

    # Fetch messages around the friend's last participation (window: ±12 hours)
    friend_last_date = row["last_date"]
    window_ns = 12 * 3600 * 1_000_000_000  # 12 hours in nanoseconds
    window_start = friend_last_date - window_ns
    window_end = friend_last_date + window_ns

    friend_context = _group_messages_query(
        db, chat_ids, limit,
        extra_where="AND m.date BETWEEN ? AND ?",
        extra_params=(window_start, window_end),
    )
    db.close()

    # Merge: recent + friend context, deduplicate by timestamp+handle_id, sort by timestamp
    seen = set()
    merged = []
    for m in recent + friend_context:
        key = (m["timestamp"], m.get("handle_id"), m.get("is_from_me"))
        if key not in seen:
            seen.add(key)
            merged.append(m)

    merged.sort(key=lambda m: m["timestamp"], reverse=True)
    # Cap total to avoid blowing up the prompt
    return merged[:limit * 2]
