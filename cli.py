#!/usr/bin/env python3
"""
Llama 3 Local AI Coding Assistant - Zero-Dependency CLI
Connects directly to your local Ollama instance (default: http://localhost:11434).
No external pip dependencies required.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Allow importing pure-stdlib shared prompt & context utilities from backend/
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from backend.prompts import get_system_prompt
    from backend.context_utils import prune_messages_to_budget
except ImportError:
    _FALLBACK_PROMPTS = {
        "general": "You are an expert AI Senior Software Engineer. Write clean, idiomatic, well-tested code.",
        "review": "You are a Senior Security & QA Code Auditor. Analyze code for bugs, vulnerabilities, and edge cases.",
        "refactor": "You are a Software Architect. Refactor code for readability, SOLID design, and Big-O performance.",
        "test": "You are a TDD specialist. Generate comprehensive unit tests covering happy paths and edge cases.",
        "explain": "You are a technical educator. Explain the provided code step-by-step in clear English.",
    }

    def get_system_prompt(mode: Optional[str] = "general", concise: bool = False) -> str:
        prompt = _FALLBACK_PROMPTS.get(mode or "general", _FALLBACK_PROMPTS["general"])
        if concise:
            prompt += "\n\nBe concise and direct."
        return prompt

    def prune_messages_to_budget(messages: List[Dict[str, str]], num_ctx: int = 8192, reserve_output_tokens: int = 1024) -> List[Dict[str, str]]:
        return messages


OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")


def check_ollama() -> Tuple[bool, object]:
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())
            installed = [m.get("name") for m in data.get("models", []) if m.get("name")]
            return True, installed
    except Exception as e:
        return False, str(e)


def resolve_cli_model(requested: Optional[str], installed_models: List[str]) -> str:
    if not requested:
        for m in installed_models:
            if "llama3" in m.lower():
                return m
        return installed_models[0] if installed_models else "llama3.2:latest"

    if not installed_models or requested in installed_models:
        return requested
    if f"{requested}:latest" in installed_models:
        return f"{requested}:latest"
    for m in installed_models:
        if m.startswith(f"{requested}:") or m.startswith(requested):
            return m
    for m in installed_models:
        if requested.lower() in m.lower():
            return m
    return requested


def stream_chat(
    messages: List[Dict[str, str]],
    model: str = "llama3.2:latest",
    num_ctx: int = 8192,
    temperature: float = 0.2,
    show_speed: bool = True,
) -> str:
    pruned_messages = prune_messages_to_budget(messages, num_ctx=num_ctx)
    payload = json.dumps({
        "model": model,
        "messages": pruned_messages,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_ctx": num_ctx,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    chunks: List[str] = []
    start_ts = time.perf_counter()
    first_token_ts: Optional[float] = None
    done_meta: Dict[str, object] = {}

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            for line in resp:
                if not line:
                    continue
                chunk = json.loads(line.decode("utf-8"))
                content = chunk.get("message", {}).get("content", "")
                if content:
                    if first_token_ts is None:
                        first_token_ts = time.perf_counter()
                    chunks.append(content)
                    sys.stdout.write(content)
                    sys.stdout.flush()
                if chunk.get("done", False):
                    done_meta = chunk
                    break
            print("\n")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        print(f"\n⚠️  [Ollama HTTP Error {e.code}]: {err_body}")
        if e.code == 404:
            print(f"👉 Fix: Model '{model}' is not pulled yet. Run: `ollama run {model}`")
        return ""
    except urllib.error.URLError as e:
        print(f"\n⚠️  [Error connecting to Ollama]: {e}")
        print("👉 Fix: Run `ollama serve` or open the Ollama application.")
        return ""

    if show_speed:
        wall_sec = time.perf_counter() - start_ts
        ttft_sec = (first_token_ts - start_ts) if first_token_ts is not None else wall_sec
        eval_count = done_meta.get("eval_count")
        eval_duration = done_meta.get("eval_duration")
        total_duration = done_meta.get("total_duration")

        parts = []
        if isinstance(eval_count, (int, float)) and isinstance(eval_duration, (int, float)) and eval_duration > 0:
            tps = eval_count / (eval_duration / 1_000_000_000)
            parts.append(f"⚡ {tps:.1f} tok/s")
            parts.append(f"{int(eval_count)} tokens")
        if isinstance(total_duration, (int, float)) and total_duration > 0:
            parts.append(f"{total_duration / 1_000_000_000:.2f}s")
        else:
            parts.append(f"{wall_sec:.2f}s")
        parts.append(f"TTFT {ttft_sec:.2f}s")
        print(f"[{ ' | '.join(parts) }]")

    return "".join(chunks)


def main():
    parser = argparse.ArgumentParser(description="Llama 3 AI Coding Assistant (Local CLI)")
    parser.add_argument("--model", "-m", default=None, help="Ollama model name (default: auto-detected installed model)")
    parser.add_argument("--file", "-f", help="Local code file to attach / inspect")
    parser.add_argument(
        "--action",
        "-a",
        choices=["general", "review", "refactor", "test", "explain", "bug_finder", "tests", "explainer"],
        default="general",
        help="Task mode",
    )
    parser.add_argument("--prompt", "-p", help="Single prompt execution mode")
    parser.add_argument("--context-window", "-c", type=int, default=8192, help="Context window size (num_ctx, default: 8192)")
    parser.add_argument("--temperature", "-t", type=float, default=0.2, help="Sampling temperature (default: 0.2)")
    parser.add_argument("--concise", action="store_true", help="Enable concise response mode")
    parser.add_argument(
        "--stream-speed",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Display tokens/sec telemetry after generation (default: enabled)",
    )
    args = parser.parse_args()

    ok, installed_info = check_ollama()
    installed_models = installed_info if isinstance(installed_info, list) else []
    selected_model = resolve_cli_model(args.model, installed_models)

    print("=" * 60)
    print(" 🚀 Llama 3 Local AI Coding Assistant")
    print(f" Connecting to: {OLLAMA_URL} | Model: {selected_model} | Mode: {args.action} | ctx: {args.context_window}")
    print("=" * 60)

    if not ok:
        print(f"\n⚠️  Warning: Ollama unreachable at {OLLAMA_URL}.")
        print("Please start Ollama with: ollama serve\n")
    else:
        print(f"✓ Ollama connected. Installed models: {', '.join(installed_models) if installed_models else 'None'}\n")

    sys_prompt = get_system_prompt(args.action, concise=args.concise)
    history: List[Dict[str, str]] = [{"role": "system", "content": sys_prompt}]

    file_context = ""
    if args.file:
        if os.path.exists(args.file):
            with open(args.file, "r", encoding="utf-8", errors="ignore") as f:
                code_text = f.read()
            ext = os.path.splitext(args.file)[1].lstrip(".") or "txt"
            file_context = f"\n\nFile `{args.file}` content:\n```{ext}\n{code_text}\n```"
            print(f"Loaded file context: {args.file} ({len(code_text)} characters)")
        else:
            print(f"Warning: File {args.file} not found.")

    # One-off prompt mode
    if args.prompt:
        user_msg = args.prompt + file_context
        history.append({"role": "user", "content": user_msg})
        print(f"\nPrompt: {args.prompt}")
        print("-" * 60)
        stream_chat(
            history,
            model=selected_model,
            num_ctx=args.context_window,
            temperature=args.temperature,
            show_speed=args.stream_speed,
        )
        return

    # Interactive loop
    print("Type your coding questions or instructions (type 'exit' or 'quit' to quit):")
    if file_context:
        print(f"Context from `{args.file}` is active.")
    print("-" * 60)

    while True:
        try:
            user_input = input("\n[You] > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["exit", "quit", "q"]:
                print("Exiting. Happy coding!")
                break

            full_content = user_input
            if file_context and len(history) == 1:
                full_content += file_context

            history.append({"role": "user", "content": full_content})
            print(f"\n[Llama ({args.action})] > ", end="")
            reply = stream_chat(
                history,
                model=selected_model,
                num_ctx=args.context_window,
                temperature=args.temperature,
                show_speed=args.stream_speed,
            )
            if reply:
                history.append({"role": "assistant", "content": reply})
                history = prune_messages_to_budget(history, num_ctx=args.context_window)
        except (KeyboardInterrupt, EOFError):
            print("\nSession ended.")
            break


if __name__ == "__main__":
    main()
