import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from typing import Any, Protocol

import httpx

from app.config import Settings, get_settings


class ModelProvider(Protocol):
    name: str

    async def complete(self, system: str, prompt: str) -> str: ...


class FallbackProvider:
    name = "deterministic"

    async def complete(self, system: str, prompt: str) -> str:
        evidence = prompt.split("CONTEXT:\n", 1)[-1].split("\nTASK:", 1)[0].strip()
        if not evidence:
            return "No relevant personal knowledge was found for this request."
        paragraphs = [part.strip() for part in evidence.split("\n---\n") if part.strip()]
        summary = "\n\n".join(paragraphs[:3])
        return f"Based on the indexed sources, the relevant information is:\n\n{summary}"


class OpenAIProvider:
    name = "openai"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, prompt: str) -> str:
        if not self.settings.openai_api_key:
            raise RuntimeError("OpenAI is not configured: OPENAI_API_KEY is missing")
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json={
                    "model": self.settings.openai_model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, prompt: str) -> str:
        if not self.settings.anthropic_api_key:
            raise RuntimeError("Anthropic is not configured: ANTHROPIC_API_KEY is missing")
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": self.settings.anthropic_model,
                    "system": system,
                    "max_tokens": 2048,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            return response.json()["content"][0]["text"]


class GeminiProvider:
    name = "gemini"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, prompt: str) -> str:
        if not self.settings.gemini_api_key:
            raise RuntimeError("Gemini is not configured: GEMINI_API_KEY is missing")
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"parts": [{"text": prompt}]}],
                },
            )
            response.raise_for_status()
            return response.json()["candidates"][0]["content"]["parts"][0]["text"]


class OllamaProvider:
    name = "ollama"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, prompt: str) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self.settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": self.settings.ollama_model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            if response.status_code == 404:
                raise RuntimeError("Ollama is not reachable or the configured model is unavailable")
            response.raise_for_status()
            return response.json()["message"]["content"]


class ClaudeCliProvider:
    """Runs the locally installed Claude Code CLI so answers use its logged-in subscription."""

    name = "claude-cli"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, prompt: str) -> str:
        executable = shutil.which(self.settings.claude_cli_path)
        if executable is None:
            raise RuntimeError(
                f"Claude CLI is not configured: '{self.settings.claude_cli_path}' was not found"
            )
        command = [
            executable,
            "-p",
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
            "--strict-mcp-config",
            "--system-prompt",
            system,
        ]
        if self.settings.claude_cli_model:
            command += ["--model", self.settings.claude_cli_model]
        # An API key in the environment would take precedence over the subscription login.
        env = {key: value for key, value in os.environ.items() if key != "ANTHROPIC_API_KEY"}
        try:
            completed = await asyncio.to_thread(
                subprocess.run,
                command,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                # Keep project instruction files (e.g. CLAUDE.md) out of the model context.
                cwd=tempfile.gettempdir(),
                timeout=self.settings.claude_cli_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Claude CLI timed out") from exc
        except OSError as exc:
            raise RuntimeError(f"Claude CLI could not start: {exc}") from exc
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            detail = (completed.stderr or completed.stdout).strip()[:300]
            raise RuntimeError(f"Claude CLI failed: {detail or 'no output'}") from exc
        if payload.get("is_error") or not payload.get("result"):
            raise RuntimeError(f"Claude CLI failed: {str(payload.get('result', ''))[:300]}")
        return payload["result"]


def provider_status(settings: Settings | None = None) -> dict[str, Any]:
    current = settings or get_settings()
    return {
        "deterministic": {"configured": True},
        "openai": {"configured": bool(current.openai_api_key), "model": current.openai_model},
        "anthropic": {
            "configured": bool(current.anthropic_api_key),
            "model": current.anthropic_model,
        },
        "gemini": {"configured": bool(current.gemini_api_key), "model": current.gemini_model},
        "ollama": {
            "configured": bool(current.ollama_base_url),
            "model": current.ollama_model,
            "note": "Reachability is checked when invoked",
        },
        "claude-cli": {
            "configured": shutil.which(current.claude_cli_path) is not None,
            "model": current.claude_cli_model or "CLI default",
        },
    }


def get_provider(name: str | None = None) -> ModelProvider:
    settings = get_settings()
    selected = (name or settings.model_provider).lower()
    mapping: dict[str, type] = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "gemini": GeminiProvider,
        "ollama": OllamaProvider,
        "claude-cli": ClaudeCliProvider,
        "deterministic": FallbackProvider,
    }
    provider_type = mapping.get(selected)
    if provider_type is None:
        raise RuntimeError(f"Unsupported model provider: {selected}")
    return provider_type() if selected == "deterministic" else provider_type(settings)


async def complete_with_fallback(system: str, prompt: str) -> tuple[str, str, str | None]:
    provider = get_provider()
    try:
        return await provider.complete(system, prompt), provider.name, None
    except (httpx.HTTPError, KeyError, RuntimeError, ValueError) as exc:
        return await FallbackProvider().complete(system, prompt), "deterministic", str(exc)
