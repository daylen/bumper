"""Bumper's local stdio MCP server. Only normalized, bounded reads are exposed."""
import json
import sqlite3
import time
from contextlib import closing

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from contacts import build_contact_map
from db import get_chat_db
from queries import _extract_attributed_body

server = FastMCP("bumper")
SCHEMA = """
CREATE TEMP TABLE people(handle_id INTEGER PRIMARY KEY, name TEXT, address TEXT);
CREATE TEMP VIEW chats AS SELECT ROWID AS id, display_name AS name,
    chat_identifier AS identifier FROM chat;
CREATE TEMP VIEW participants AS SELECT chat_id, handle_id FROM chat_handle_join;
CREATE TEMP VIEW messages AS SELECT m.ROWID AS id, j.chat_id, m.guid,
    m.handle_id, m.is_from_me AS outgoing,
    datetime(m.date / 1000000000 + 978307200, 'unixepoch', 'localtime') AS sent_at,
    coalesce(nullif(m.text,''), decode_body(m.attributedBody)) AS body,
    m.item_type, m.associated_message_type AS reaction,
    m.associated_message_guid AS target_guid
    FROM message m JOIN chat_message_join j ON j.message_id=m.ROWID;
CREATE TEMP VIEW attachments AS SELECT j.message_id, a.ROWID AS id,
    a.mime_type, a.transfer_name AS name
    FROM attachment a JOIN message_attachment_join j ON j.attachment_id=a.ROWID;
"""
VIEWS = {"chats", "participants", "messages", "attachments"}
SOURCES = {"message", "chat_message_join", "chat", "chat_handle_join",
           "attachment", "message_attachment_join"}
FUNCTIONS = set("""
abs avg cast char coalesce count date datetime dense_rank first_value glob
group_concat hex ifnull iif instr julianday lag last_value lead length like
lower ltrim max min nullif ntile percent_rank printf rank replace round
row_number rtrim strftime substr substring sum time total trim typeof
unixepoch upper decode_body
""".split())


def authorize(action, table, column, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and column.lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if database == "temp" and table in VIEWS | {"people"}:
            return sqlite3.SQLITE_OK
        if table in SOURCES and (source in VIEWS or column == ""):
            return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def query(db, sql):
    db.execute("PRAGMA temp_store=MEMORY")
    db.create_function("decode_body", 1, _extract_attributed_body, deterministic=True)
    db.executescript(SCHEMA)
    handles = db.execute("SELECT ROWID, id FROM handle WHERE id IS NOT NULL").fetchall()
    names = build_contact_map([address for _, address in handles])
    db.executemany("INSERT INTO people VALUES (?,?,?)",
                   ((i, names.get(address), address) for i, address in handles))
    db.execute("PRAGMA query_only=ON")
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2_000_000)
    db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 64)
    db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 16000)
    deadline = time.monotonic() + 12
    db.set_progress_handler(lambda: time.monotonic() > deadline, 5000)
    db.set_authorizer(authorize)
    cursor = db.execute(sql)
    rows = []
    size = 0
    for row in cursor:
        values = [v[:2000] + "… [clipped]" if isinstance(v, str) and len(v) > 2000
                  else v for v in row]
        size += len(json.dumps(values, ensure_ascii=False))
        if len(rows) >= 150 or size > 24000:
            return dict(columns=[c[0] for c in cursor.description], rows=rows, truncated=True)
        rows.append(values)
    return dict(columns=[c[0] for c in cursor.description], rows=rows, truncated=False)


@server.tool(annotations=ToolAnnotations(readOnlyHint=True), structured_output=False)
def run_sql(sql: str) -> str:
    """Run one SQLite SELECT on local Messages. Up to 150 rows, 24k chars.
    people(handle_id,name,address), chats(id,name,identifier),
    participants(chat_id,handle_id), attachments(id,message_id,mime_type,name),
    messages(id,chat_id,guid,handle_id,outgoing,sent_at,body,item_type,reaction,target_guid).
    sent_at is local YYYY-MM-DD HH:MM:SS. Names and body can be NULL.
    Use item_type=0 AND reaction=0 for regular messages. Join participants for
    recipients of outgoing messages. Use unique aliases for computed columns.
    """
    try:
        with closing(get_chat_db()) as db:
            return json.dumps(query(db, sql), ensure_ascii=False)
    except sqlite3.OperationalError as exc:
        if "unable to open" in str(exc):
            return "Messages unavailable. Check Full Disk Access for the backend terminal."
        return f"SQLite error: {exc}"
    except sqlite3.Error as exc:
        return f"SQLite error: {exc}"


if __name__ == "__main__":
    server.run()
