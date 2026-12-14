import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from openai_codex import ApprovalMode, Sandbox

import ask_agent
import dashboard
import db
from main import app


class DashboardTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db, "APP_DB_PATH", Path(tmp) / "test.db"))
        self.enterContext(patch.object(ask_agent, "HOME", Path(tmp) / "codex"))
        self.client = self.enterContext(TestClient(app, base_url="http://localhost"))
        self.client.headers["Authorization"] = "Bearer bumper-local"
        self.messages = [dict(is_from_me=False, text="Hike tomorrow?", timestamp=100)]
        self.enterContext(patch.object(dashboard, "conversation", return_value=self.messages))
        self.enterContext(patch("main.conversation", return_value=self.messages))
        self.enterContext(patch.object(dashboard, "sibling_handle_ids", return_value=(1,)))
        self.enterContext(patch.object(dashboard, "recent_group_messages_for_handle",
                                      return_value=[dict(is_from_me=True, text="Trail map", timestamp=50)]))
        self.sdk = self.enterContext(patch.object(ask_agent, "AsyncCodex"))
        self.codex = self.sdk.return_value.__aenter__.return_value
        self.codex.account = AsyncMock(return_value=SimpleNamespace(requires_openai_auth=False))
        self.codex.thread_start = AsyncMock()
        self.run_prompt = self.codex.thread_start.return_value.run = AsyncMock(
            return_value=SimpleNamespace(status=SimpleNamespace(value="completed"), final_response="Result")
        )

    def test_suggestions(self):
        for route, instruction in [("suggest-reply", "draft a reply"),
                                   ("suggest-reply?reachout=true", "reach out"),
                                   ("suggest-gift", "gift advisor")]:
            result = self.client.post("/api/friends/1/" + route)
            self.assertEqual(result.json()["suggestion"], "Result")
            options = self.codex.thread_start.call_args.kwargs
            self.assertTrue(options["ephemeral"])
            self.assertEqual(options["sandbox"], Sandbox.read_only)
            self.assertEqual(options["approval_mode"], ApprovalMode.deny_all)
            self.assertIn(instruction, options["base_instructions"])
            prompt = self.run_prompt.call_args.args[0]
            self.assertIn("Hike tomorrow?", prompt)
            self.assertIn("Trail map", prompt)
            self.assertFalse(any("mcp_servers.bumper" in x for x in self.sdk.call_args.args[0].config_overrides))
        self.assertEqual(self.codex.thread_start.await_count, 3)

    def test_insights_cache(self):
        url = "/api/friends/1/insights"
        self.assertIsNone(self.client.get(url).json()["insights"])
        self.assertEqual(self.client.post(url).json()["insights"], "Result")
        self.assertFalse(self.client.post(url).json()["stale"])
        self.messages[0]["timestamp"] += 1
        self.assertTrue(self.client.get(url).json()["stale"])
        self.assertTrue(self.client.post(url).json()["stale"])
        self.run_prompt.assert_awaited_once()
        self.assertFalse(self.client.post(url + "?refresh=true").json()["stale"])
        self.assertEqual(self.run_prompt.await_count, 2)

    def test_sign_in_and_empty_result(self):
        url = "/api/friends/1/insights"
        self.codex.account.return_value = SimpleNamespace(requires_openai_auth=True, account=None)
        self.assertEqual(self.client.post(url).status_code, 503)
        self.codex.account.return_value.requires_openai_auth = False
        self.run_prompt.return_value.final_response = ""
        self.assertEqual(self.client.post(url).status_code, 502)
        self.assertIsNone(self.client.get(url).json()["insights"])
