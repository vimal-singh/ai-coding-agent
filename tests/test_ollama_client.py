import json
import sys
import unittest
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ollama_client import OllamaClient


class TestOllamaClient(unittest.IsolatedAsyncioTestCase):
    async def test_resolve_model_name(self):
        client = OllamaClient()
        installed = ["llama3.2:latest", "qwen2.5-coder:7b", "deepseek-r1:8b"]

        self.assertEqual(await client.resolve_model_name("qwen2.5-coder:7b", installed), "qwen2.5-coder:7b")
        self.assertEqual(await client.resolve_model_name("llama3.2", installed), "llama3.2:latest")
        self.assertEqual(await client.resolve_model_name("qwen2.5-coder", installed), "qwen2.5-coder:7b")
        self.assertEqual(await client.resolve_model_name("DEEPSEEK", installed), "deepseek-r1:8b")
        self.assertEqual(await client.resolve_model_name("missing-model", installed), "missing-model")
        self.assertEqual(await client.resolve_model_name("llama3", []), "llama3")

    async def test_model_list_ttl_cache_and_invalidation(self):
        tags_calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal tags_calls
            if request.url.path == "/api/tags":
                tags_calls += 1
                return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
            return httpx.Response(404)

        client = OllamaClient(base_url="http://mock-ollama:11434", cache_ttl=60.0)
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            first = await client.list_models()
            second = await client.list_models()
            self.assertEqual(len(first), 1)
            self.assertEqual(first, second)
            self.assertEqual(tags_calls, 1)

            # force_refresh bypasses cache
            await client.list_models(force_refresh=True)
            self.assertEqual(tags_calls, 2)

            # invalidate_model_cache triggers refresh on next call
            client.invalidate_model_cache()
            await client.list_models()
            self.assertEqual(tags_calls, 3)
        finally:
            await client.close()

    async def test_stream_chat_options_and_telemetry(self):
        captured_payload = {}
        tags_calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal tags_calls, captured_payload
            if request.url.path == "/api/tags":
                tags_calls += 1
                return httpx.Response(200, json={"models": [{"name": "qwen2.5-coder:7b"}]})
            if request.url.path == "/api/chat":
                captured_payload = json.loads(request.content.decode("utf-8"))
                ndjson = "\n".join([
                    json.dumps({"message": {"content": "def "}, "done": False}),
                    json.dumps({"message": {"content": "ok(): pass"}, "done": False}),
                    json.dumps({
                        "message": {"content": ""},
                        "done": True,
                        "eval_count": 50,
                        "eval_duration": 1_000_000_000,
                        "total_duration": 1_250_000_000,
                        "prompt_eval_count": 20,
                    }),
                ])
                return httpx.Response(200, content=ndjson.encode("utf-8"))
            return httpx.Response(404)

        client = OllamaClient(base_url="http://mock-ollama:11434", cache_ttl=60.0)
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            # Warm cache via check_health; stream_chat should not re-query /api/tags
            health = await client.check_health()
            self.assertEqual(health["status"], "connected")
            self.assertEqual(tags_calls, 1)

            events = []
            async for sse_line in client.stream_chat(
                model="qwen2.5-coder",
                messages=[{"role": "user", "content": "hi"}],
                temperature=0.1,
                num_ctx=16384,
                top_p=0.85,
                repeat_penalty=1.15,
            ):
                events.append(json.loads(sse_line.removeprefix("data: ").strip()))

            self.assertEqual(tags_calls, 1)
            self.assertEqual(captured_payload["model"], "qwen2.5-coder:7b")
            self.assertEqual(captured_payload["options"]["num_ctx"], 16384)
            self.assertEqual(captured_payload["options"]["temperature"], 0.1)
            self.assertEqual(captured_payload["options"]["top_p"], 0.85)
            self.assertEqual(captured_payload["options"]["repeat_penalty"], 1.15)

            self.assertEqual(len(events), 3)
            self.assertEqual(events[0]["content"], "def ")
            self.assertEqual(events[1]["content"], "ok(): pass")
            self.assertTrue(events[2]["done"])
            self.assertEqual(events[2]["tokens_per_sec"], 50.0)
            self.assertEqual(events[2]["duration_sec"], 1.25)
            self.assertEqual(events[2]["eval_count"], 50)
        finally:
            await client.close()

    async def test_stream_chat_404_and_disconnect_cancellation(self):
        def handler_404(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
            return httpx.Response(404, text="model not found")

        client = OllamaClient(base_url="http://mock-ollama:11434")
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler_404))
        try:
            events = []
            async for sse in client.stream_chat(model="nonexistent", messages=[{"role": "user", "content": "hi"}]):
                events.append(json.loads(sse.removeprefix("data: ").strip()))
            self.assertEqual(len(events), 1)
            self.assertIn("not found in Ollama", events[0]["error"])
            self.assertIn("llama3.2:latest", events[0]["error"])
        finally:
            await client.close()

        # Test disconnect mid-stream aborts remaining chunks
        def handler_stream(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
            ndjson = "\n".join([
                json.dumps({"message": {"content": "chunk1"}, "done": False}),
                json.dumps({"message": {"content": "chunk2"}, "done": False}),
                json.dumps({"message": {"content": ""}, "done": True}),
            ])
            return httpx.Response(200, content=ndjson.encode("utf-8"))

        client2 = OllamaClient(base_url="http://mock-ollama:11434")
        client2._client = httpx.AsyncClient(transport=httpx.MockTransport(handler_stream))
        try:
            checks = 0

            async def disconnect_after_first() -> bool:
                nonlocal checks
                checks += 1
                return checks > 2  # False pre-stream, False for chunk1, True before chunk2

            chunks = []
            async for sse in client2.stream_chat(
                model="llama3.2:latest",
                messages=[{"role": "user", "content": "hi"}],
                is_disconnected=disconnect_after_first,
            ):
                chunks.append(sse)

            self.assertEqual(len(chunks), 1)
            self.assertIn("chunk1", chunks[0])
        finally:
            await client2.close()

    async def test_stream_chat_connect_error(self):
        def handler_connect_err(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        client = OllamaClient(base_url="http://unreachable:11434")
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler_connect_err))
        try:
            events = []
            async for sse in client.stream_chat(model="llama3", messages=[{"role": "user", "content": "hi"}]):
                events.append(json.loads(sse.removeprefix("data: ").strip()))
            self.assertEqual(len(events), 1)
            self.assertIn("Cannot connect to Ollama", events[0]["error"])
        finally:
            await client.close()


if __name__ == "__main__":
    unittest.main()
