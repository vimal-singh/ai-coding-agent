import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.main import _disconnect_aware_stream, app, client, prune_messages_to_budget


class TestContextPruning(unittest.TestCase):
    def test_prune_messages_keeps_system_and_recent_turns(self):
        messages = [
            {"role": "system", "content": "System instructions"},
            {"role": "user", "content": "A" * 2000},     # ~504 tokens
            {"role": "assistant", "content": "B" * 2000}, # ~504 tokens
            {"role": "user", "content": "Recent question"},
            {"role": "assistant", "content": "Recent answer"},
        ]
        # num_ctx=1200 -> reserve=300 -> budget=900; oldest A/B turns must drop
        pruned = prune_messages_to_budget(messages, num_ctx=1200, reserve_output_tokens=300)
        self.assertEqual(pruned[0]["role"], "system")
        contents = [m["content"] for m in pruned]
        self.assertIn("Recent question", contents)
        self.assertIn("Recent answer", contents)
        self.assertNotIn("A" * 2000, contents)

    def test_prune_messages_always_keeps_latest_message(self):
        messages = [
            {"role": "system", "content": "Sys"},
            {"role": "user", "content": "X" * 10000},
        ]
        pruned = prune_messages_to_budget(messages, num_ctx=512)
        self.assertEqual(len(pruned), 2)
        self.assertEqual(pruned[1]["content"], "X" * 10000)


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.test_client = TestClient(app)

    def test_health_and_presets_and_models(self):
        with patch.object(
            client,
            "check_health",
            new=AsyncMock(return_value={"status": "connected", "models": ["llama3.2:latest"], "has_llama3": True}),
        ):
            res = self.test_client.get("/api/health")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["backend"], "ok")
            self.assertEqual(res.json()["ollama"]["status"], "connected")

        with patch.object(
            client,
            "list_models",
            new=AsyncMock(return_value=[{"name": "qwen2.5-coder:7b"}]),
        ) as mock_list:
            res = self.test_client.get("/api/models?refresh=true")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["models"][0]["name"], "qwen2.5-coder:7b")
            mock_list.assert_awaited_once_with(force_refresh=True)

        presets_res = self.test_client.get("/api/presets")
        self.assertEqual(presets_res.status_code, 200)
        self.assertEqual(presets_res.json()["default_mode"], "general")
        self.assertTrue(len(presets_res.json()["presets"]) >= 5)

    def test_chat_endpoint_streams_and_forwards_options(self):
        captured_kwargs = {}

        async def fake_stream_chat(**kwargs):
            captured_kwargs.update(kwargs)
            yield f"data: {json.dumps({'content': 'Hello', 'done': False})}\n\n"
            yield f"data: {json.dumps({'content': '', 'done': True, 'tokens_per_sec': 42.0, 'eval_count': 10})}\n\n"

        with patch.object(client, "stream_chat", side_effect=fake_stream_chat):
            res = self.test_client.post(
                "/api/chat",
                json={
                    "model": "qwen2.5-coder:7b",
                    "messages": [{"role": "user", "content": "Write a sort"}],
                    "mode": "refactor",
                    "temperature": 0.15,
                    "num_ctx": 16384,
                    "concise": True,
                },
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn("Hello", res.text)
            self.assertIn('"tokens_per_sec": 42.0', res.text)
            self.assertEqual(captured_kwargs["num_ctx"], 16384)
            self.assertEqual(captured_kwargs["temperature"], 0.15)
            # System prompt injected with concise instruction
            sys_msg = captured_kwargs["messages"][0]
            self.assertEqual(sys_msg["role"], "system")
            self.assertIn("concise", sys_msg["content"].lower())

    def test_quick_action_validation_and_stream(self):
        bad_res = self.test_client.post(
            "/api/quick-action",
            json={"action": "unknown_op", "code": "print(1)"},
        )
        self.assertEqual(bad_res.status_code, 400)

        async def fake_stream_chat(**kwargs):
            yield f"data: {json.dumps({'content': 'Reviewed', 'done': True})}\n\n"

        with patch.object(client, "stream_chat", side_effect=fake_stream_chat):
            ok_res = self.test_client.post(
                "/api/quick-action",
                json={"action": "review", "code": "x = 1", "language": "python", "num_ctx": 4096},
            )
            self.assertEqual(ok_res.status_code, 200)
            self.assertIn("Reviewed", ok_res.text)


class TestDisconnectAwareStream(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_closes_upstream_generator(self):
        closed = False

        async def upstream():
            nonlocal closed
            try:
                yield "data: 1\n\n"
                yield "data: 2\n\n"
                yield "data: 3\n\n"
            finally:
                closed = True

        class DummyRequest:
            def __init__(self):
                self.calls = 0

            async def is_disconnected(self) -> bool:
                self.calls += 1
                return self.calls >= 2

        out = []
        async for chunk in _disconnect_aware_stream(DummyRequest(), upstream()):
            out.append(chunk)

        self.assertEqual(out, ["data: 1\n\n"])
        self.assertTrue(closed)


if __name__ == "__main__":
    unittest.main()
