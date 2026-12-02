import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from .context_utils import estimate_message_tokens, prune_messages_to_budget
    from .ollama_client import OllamaClient
    from .prompts import PRESET_MODES, get_system_prompt, resolve_mode
except ImportError:
    from context_utils import estimate_message_tokens, prune_messages_to_budget
    from ollama_client import OllamaClient
    from prompts import PRESET_MODES, get_system_prompt, resolve_mode

STATIC_DIR = Path(__file__).parent / "static"

client = OllamaClient()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await client.start()
    try:
        yield
    finally:
        await client.close()


app = FastAPI(
    title="Llama 3 Local AI Coding Assistant Backend",
    version="1.1.0",
    description="FastAPI service connecting local React/Web interface with Ollama Llama 3 models",
    lifespan=lifespan,
)

# Enable CORS for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files if directory exists
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str = "llama3.2:latest"
    messages: List[ChatMessage]
    mode: Optional[str] = "general"
    custom_system_prompt: Optional[str] = None
    temperature: Optional[float] = Field(default=0.2, ge=0.0, le=2.0)
    num_ctx: Optional[int] = Field(default=8192, ge=512, le=131072)
    top_p: Optional[float] = Field(default=0.9, ge=0.0, le=1.0)
    repeat_penalty: Optional[float] = Field(default=1.1, ge=0.5, le=2.0)
    concise: Optional[bool] = False


class QuickActionRequest(BaseModel):
    action: str  # "review" | "explain" | "test" | "optimize" | "fix"
    code: str
    language: Optional[str] = "python"
    model: Optional[str] = "llama3.2:latest"
    temperature: Optional[float] = Field(default=0.2, ge=0.0, le=2.0)
    num_ctx: Optional[int] = Field(default=8192, ge=512, le=131072)


class PullModelRequest(BaseModel):
    name: str


SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


async def _disconnect_aware_stream(request: Request, generator):
    """Wrap an async SSE generator to close upstream cleanly on client disconnect."""
    try:
        async for chunk in generator:
            if await request.is_disconnected():
                break
            yield chunk
    except asyncio.CancelledError:
        pass
    finally:
        await generator.aclose()


@app.get("/")
def read_root():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {
        "name": "Llama 3 Coding Assistant API",
        "status": "online",
        "endpoints": ["/api/health", "/api/models", "/api/presets", "/api/chat"],
    }


@app.get("/api/health")
async def health_check():
    ollama_status = await client.check_health()
    return {
        "backend": "ok",
        "ollama": ollama_status,
    }


@app.get("/api/models")
async def get_models(refresh: bool = False):
    models = await client.list_models(force_refresh=refresh)
    return {"models": models}


@app.post("/api/pull")
async def pull_model(req: PullModelRequest):
    return StreamingResponse(
        client.stream_pull(req.name),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@app.get("/api/presets")
def get_presets():
    return {
        "presets": PRESET_MODES,
        "default_mode": "general",
    }


@app.post("/api/chat")
async def chat_stream(req: ChatRequest, request: Request):
    system_prompt = req.custom_system_prompt or get_system_prompt(
        req.mode or "general",
        concise=bool(req.concise),
    )

    raw_messages: List[Dict[str, str]] = []
    has_system = any(m.role == "system" for m in req.messages)
    if not has_system:
        raw_messages.append({"role": "system", "content": system_prompt})

    for m in req.messages:
        raw_messages.append({"role": m.role, "content": m.content})

    num_ctx = req.num_ctx if req.num_ctx is not None else 8192
    ollama_messages = prune_messages_to_budget(raw_messages, num_ctx=num_ctx)

    generator = client.stream_chat(
        model=req.model,
        messages=ollama_messages,
        temperature=req.temperature if req.temperature is not None else 0.2,
        num_ctx=num_ctx,
        top_p=req.top_p if req.top_p is not None else 0.9,
        repeat_penalty=req.repeat_penalty if req.repeat_penalty is not None else 1.1,
        is_disconnected=request.is_disconnected,
    )

    return StreamingResponse(
        _disconnect_aware_stream(request, generator),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@app.post("/api/quick-action")
async def quick_action(req: QuickActionRequest, request: Request):
    action_prompts = {
        "review": f"Please perform a detailed code review of this {req.language} code:\n```{req.language}\n{req.code}\n```",
        "explain": f"Please explain how this {req.language} code works step-by-step:\n```{req.language}\n{req.code}\n```",
        "test": f"Please generate comprehensive unit tests for this {req.language} code:\n```{req.language}\n{req.code}\n```",
        "optimize": f"Please optimize and refactor this {req.language} code for performance and readability:\n```{req.language}\n{req.code}\n```",
        "fix": f"Please analyze and fix bugs, errors, or security flaws in this {req.language} code:\n```{req.language}\n{req.code}\n```",
    }

    prompt = action_prompts.get(req.action)
    if not prompt:
        raise HTTPException(status_code=400, detail=f"Unknown action: {req.action}")

    mode = resolve_mode(req.action)
    system_prompt = get_system_prompt(mode)
    num_ctx = req.num_ctx if req.num_ctx is not None else 8192

    messages = prune_messages_to_budget(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        num_ctx=num_ctx,
    )

    generator = client.stream_chat(
        model=req.model or "llama3.2:latest",
        messages=messages,
        temperature=req.temperature if req.temperature is not None else 0.2,
        num_ctx=num_ctx,
        is_disconnected=request.is_disconnected,
    )

    return StreamingResponse(
        _disconnect_aware_stream(request, generator),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
