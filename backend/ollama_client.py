import os
import json
import time
import logging
from typing import AsyncGenerator, Awaitable, Callable, Dict, Any, List, Optional
import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ollama_client")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

DisconnectCheck = Optional[Callable[[], Awaitable[bool]]]


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_BASE_URL, cache_ttl: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.cache_ttl = cache_ttl
        self._client: Optional[httpx.AsyncClient] = None
        self._models_cache: List[Dict[str, Any]] = []
        self._models_cache_ts: float = 0.0
        self._models_cache_populated: bool = False

    async def start(self) -> None:
        """Initialize the shared persistent HTTPX connection pool."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
                timeout=httpx.Timeout(180.0, connect=10.0),
            )
            logger.info("Initialized persistent HTTPX connection pool for Ollama")

    async def close(self) -> None:
        """Close the shared HTTPX connection pool cleanly."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            logger.info("Closed persistent HTTPX connection pool")
        self._client = None

    def _get_client(self) -> httpx.AsyncClient:
        """Return the active AsyncClient, lazily creating one if needed."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
                timeout=httpx.Timeout(180.0, connect=10.0),
            )
        return self._client

    def invalidate_model_cache(self) -> None:
        """Invalidate cached model list so the next lookup refreshes from Ollama."""
        self._models_cache_populated = False
        self._models_cache_ts = 0.0

    def _is_cache_valid(self) -> bool:
        return (
            self._models_cache_populated
            and (time.monotonic() - self._models_cache_ts) < self.cache_ttl
        )

    def _update_model_cache(self, models: List[Dict[str, Any]]) -> None:
        self._models_cache = models
        self._models_cache_ts = time.monotonic()
        self._models_cache_populated = True

    async def check_health(self) -> Dict[str, Any]:
        """Check if Ollama service is reachable and retrieve installed models."""
        try:
            client = self._get_client()
            res = await client.get(f"{self.base_url}/api/tags", timeout=3.0)
            if res.status_code == 200:
                data = res.json()
                raw_models = data.get("models", [])
                self._update_model_cache(raw_models)
                model_names = [m.get("name") for m in raw_models if m.get("name")]
                return {
                    "status": "connected",
                    "base_url": self.base_url,
                    "models": model_names,
                    "has_llama3": any("llama" in m.lower() for m in model_names),
                }
            return {"status": "error", "message": f"Unexpected status: {res.status_code}"}
        except httpx.ConnectError:
            return {
                "status": "disconnected",
                "message": f"Could not connect to Ollama at {self.base_url}. Make sure 'ollama serve' or the Ollama app is running.",
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def stream_pull(self, model_name: str) -> AsyncGenerator[str, None]:
        """Stream model pull/download progress from Ollama /api/pull."""
        payload = {"name": model_name, "stream": True}
        client = self._get_client()
        try:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/pull",
                json=payload,
                timeout=httpx.Timeout(1800.0, connect=10.0),
            ) as response:
                if response.status_code != 200:
                    err_bytes = await response.aread()
                    yield f"data: {json.dumps({'error': f'Ollama error {response.status_code}: {err_bytes.decode()}'})}\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    yield f"data: {line}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        finally:
            self.invalidate_model_cache()

    async def list_models(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """List models installed locally in Ollama, using a TTL cache by default."""
        if not force_refresh and self._is_cache_valid():
            return self._models_cache

        try:
            client = self._get_client()
            res = await client.get(f"{self.base_url}/api/tags", timeout=4.0)
            if res.status_code == 200:
                models = res.json().get("models", [])
                self._update_model_cache(models)
                return models
            return self._models_cache if self._models_cache_populated else []
        except Exception:
            return self._models_cache if self._models_cache_populated else []

    async def get_installed_model_names(self, force_refresh: bool = False) -> List[str]:
        """Return installed model tag names using the TTL cache."""
        models = await self.list_models(force_refresh=force_refresh)
        return [m["name"] for m in models if m.get("name")]

    async def resolve_model_name(self, requested_model: str, installed_models: List[str]) -> str:
        """Resolve requested model to the best matching installed tag."""
        if not installed_models:
            return requested_model

        # Exact match
        if requested_model in installed_models:
            return requested_model

        # Try with :latest
        if f"{requested_model}:latest" in installed_models:
            return f"{requested_model}:latest"

        # Try prefix match (e.g. "llama3" matching "llama3:latest" or "llama3:8b")
        for m in installed_models:
            if m.startswith(f"{requested_model}:") or m.startswith(requested_model):
                return m

        # Try case-insensitive substring
        for m in installed_models:
            if requested_model.lower() in m.lower():
                return m

        # Preserve requested model name so Ollama returns a clear 404 hint
        return requested_model

    @staticmethod
    def compute_telemetry(chunk_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract token counts and compute tokens/sec and duration from Ollama done chunk."""
        eval_count = chunk_data.get("eval_count")
        eval_duration = chunk_data.get("eval_duration")
        total_duration = chunk_data.get("total_duration")
        prompt_eval_count = chunk_data.get("prompt_eval_count")

        tokens_per_sec = None
        if isinstance(eval_count, (int, float)) and isinstance(eval_duration, (int, float)) and eval_duration > 0:
            tokens_per_sec = round(eval_count / (eval_duration / 1_000_000_000), 2)

        duration_sec = None
        if isinstance(total_duration, (int, float)) and total_duration > 0:
            duration_sec = round(total_duration / 1_000_000_000, 2)

        return {
            "eval_count": eval_count,
            "eval_duration": eval_duration,
            "total_duration": total_duration,
            "prompt_eval_count": prompt_eval_count,
            "tokens_per_sec": tokens_per_sec,
            "duration_sec": duration_sec,
        }

    async def stream_chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        num_ctx: int = 8192,
        top_p: float = 0.9,
        repeat_penalty: float = 1.1,
        is_disconnected: DisconnectCheck = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion tokens from Ollama's /api/chat.
        Yields Server-Sent Events (SSE) data formatted chunks.
        """
        installed_models = await self.get_installed_model_names()
        actual_model = await self.resolve_model_name(model, installed_models)
        logger.info(
            "Stream request: requested='%s' -> resolved='%s' (num_ctx=%s, messages=%d)",
            model,
            actual_model,
            num_ctx,
            len(messages),
        )

        if is_disconnected is not None and await is_disconnected():
            logger.info("Client disconnected before Ollama stream started; aborting")
            return

        payload = {
            "model": actual_model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_ctx": num_ctx,
                "top_p": top_p,
                "repeat_penalty": repeat_penalty,
            },
        }

        client = self._get_client()
        try:
            async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                if response.status_code != 200:
                    err_bytes = await response.aread()
                    err_msg = err_bytes.decode("utf-8", errors="ignore")

                    hint = ""
                    if response.status_code == 404:
                        hint = f" Model '{actual_model}' not found in Ollama. Pull it in terminal with: `ollama run {actual_model}`"
                        if installed_models:
                            hint += f" (Installed models: {', '.join(installed_models)})"
                        else:
                            hint += " (No models currently installed in Ollama)."

                    error_json = json.dumps({"error": f"Ollama {response.status_code}: {err_msg}.{hint}"})
                    yield f"data: {error_json}\n\n"
                    return

                async for line in response.aiter_lines():
                    if is_disconnected is not None and await is_disconnected():
                        logger.info("Client disconnected mid-stream; closing upstream Ollama stream")
                        return

                    if not line:
                        continue
                    try:
                        chunk_data = json.loads(line)
                        message_obj = chunk_data.get("message", {})
                        content_piece = message_obj.get("content", "")
                        done = chunk_data.get("done", False)

                        out_payload: Dict[str, Any] = {
                            "content": content_piece,
                            "done": done,
                        }
                        if done:
                            out_payload.update(self.compute_telemetry(chunk_data))

                        yield f"data: {json.dumps(out_payload)}\n\n"
                        if done:
                            break
                    except json.JSONDecodeError:
                        continue
        except httpx.ConnectError:
            err = json.dumps({
                "error": (
                    f"Cannot connect to Ollama at {self.base_url}. "
                    "Please verify Ollama is running (`ollama serve` or open the Ollama app on your Mac)."
                )
            })
            yield f"data: {err}\n\n"
        except Exception as e:
            err = json.dumps({"error": f"Backend exception: {str(e)}"})
            yield f"data: {err}\n\n"
