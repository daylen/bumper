import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import ask_agent
import ask_tools
import db
from main import app


FIXTURE = """
CREATE TABLE handle(id);
INSERT INTO handle VALUES ('example@test.invalid');
CREATE TABLE chat(display_name,chat_identifier);
INSERT INTO chat VALUES ('Hiking','hike');
CREATE TABLE chat_handle_join(chat_id,handle_id);
INSERT INTO chat_handle_join VALUES (1,1);
CREATE TABLE chat_message_join(chat_id,message_id);
INSERT INTO chat_message_join VALUES (1,1),(1,2),(1,3);
CREATE TABLE message(guid,handle_id,is_from_me,date,text,attributedBody,
                     item_type,associated_message_type,associated_message_guid);
INSERT INTO message VALUES ('a',1,0,1000000000,'Trail at noon?',NULL,0,0,NULL),
 ('b',0,1,2000000000,NULL,X'4E53537472696E672B03596573',0,0,NULL),
 ('c',1,0,3000000000,NULL,NULL,0,2003,'p:0/b');
CREATE TABLE attachment(mime_type,transfer_name);
CREATE TABLE message_attachment_join(message_id,attachment_id);
"""


class AskTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for key in ("CHAT_DB_PATH", "APP_DB_PATH"):
            self.enterContext(patch.object(db, key, Path(tmp.name) / key))
        self.enterContext(patch.object(ask_tools, "build_contact_map",
                                      return_value={"example@test.invalid": "Sam"}))
        with closing(sqlite3.connect(db.CHAT_DB_PATH)) as conn:
            conn.executescript(FIXTURE)
        self.client = self.enterContext(TestClient(app, base_url="http://localhost"))
        self.client.headers["Authorization"] = "Bearer bumper-local"

    def test_lookup(self):
        result = ask_tools.run_sql("""
            SELECT m.body FROM messages m JOIN participants p ON p.chat_id=m.chat_id
            JOIN people h ON p.handle_id=h.handle_id WHERE h.name='Sam'
            AND m.reaction=0 ORDER BY m.sent_at
        """)
        self.assertEqual(json.loads(result)["rows"], [["Trail at noon?"], ["Yes"]])
        self.assertEqual(json.loads(ask_tools.run_sql("SELECT count(*) FROM messages"))["rows"], [[3]])
        self.assertEqual(self.client.get("/api/ask/message/2").json()["body"], "Yes")

    def test_restrictions(self):
        for sql in ["DELETE FROM messages", "ATTACH ':memory:' AS x", "PRAGMA database_list",
                    "SELECT * FROM sqlite_master", "SELECT text FROM message",
                    "SELECT load_extension('x')", "SELECT 1;SELECT 2"]:
            self.assertIn("SQLite error", ask_tools.run_sql(sql), sql)

    def test_stream_and_resume(self):
        calls = []

        async def fake(prompt, thread):
            calls.append(thread)
            yield {"sql": "SELECT 1"}
            yield {"delta": "Hello"}
            yield {"answer": "Hello", "thread": "internal-id"}

        with patch.object(ask_agent, "run", fake):
            session = None
            for question in ("Start", "Again"):
                response = self.client.post("/api/ask", json=dict(question=question, session=session))
                self.assertNotIn("internal-id", response.text)
                session = json.loads(response.text.splitlines()[-1])["session"]
            self.assertEqual(calls, [None, "internal-id"])
            self.assertEqual(len(self.client.get("/api/ask").json()), 1)
            history = self.client.get("/api/ask/history/" + session).json()
            self.assertEqual(history[1]["queries"], ["SELECT 1"])
            self.assertEqual(self.client.post("/api/ask", json=dict(question="X", session="foreign")).status_code, 404)

    def test_browser_boundary(self):
        self.assertEqual(self.client.get("/api/ask", headers={"Host": "foreign.invalid"}).status_code, 400)
        self.assertEqual(self.client.options("/api/ask", headers={
            "Origin": "https://foreign.invalid", "Access-Control-Request-Method": "POST"
        }).status_code, 400)
        self.client.headers.clear()
        self.assertIn(self.client.get("/api/ask").status_code, (401, 403))
