from __future__ import annotations

import json
import os
import traceback
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


DEFAULT_MODELS = {
    "openai": "gpt-5.5",
    "anthropic": "claude-opus-4-7",
    "gemini": "gemini-3.1-pro-preview",
}


@dataclass(frozen=True)
class ProviderSpec:
    provider: str
    model: str

    @classmethod
    def parse(cls, value: str) -> "ProviderSpec":
        if ":" in value:
            provider, model = value.split(":", 1)
        else:
            provider = value
            model = DEFAULT_MODELS.get(provider, "")
        provider = provider.strip().lower()
        model = model.strip()
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"unknown provider {provider!r}")
        if not model:
            raise ValueError(f"missing model for provider {provider!r}")
        return cls(provider, model)

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"


@dataclass(frozen=True)
class ProviderResult:
    status: str
    text: str


def default_provider_specs() -> list[ProviderSpec]:
    specs: list[ProviderSpec] = []
    if os.environ.get("OPENAI_API_KEY"):
        specs.append(ProviderSpec("openai", DEFAULT_MODELS["openai"]))
    if os.environ.get("ANTHROPIC_API_KEY"):
        specs.append(ProviderSpec("anthropic", DEFAULT_MODELS["anthropic"]))
    if os.environ.get("GOOGLE_GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        specs.append(ProviderSpec("gemini", DEFAULT_MODELS["gemini"]))
    return specs


def call_provider(
    spec: ProviderSpec,
    *,
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    timeout: int,
) -> ProviderResult:
    try:
        if spec.provider == "openai":
            text = call_openai(spec.model, system_prompt, user_prompt, max_output_tokens, timeout)
        elif spec.provider == "anthropic":
            text = call_anthropic(spec.model, system_prompt, user_prompt, max_output_tokens, timeout)
        elif spec.provider == "gemini":
            text = call_gemini(spec.model, system_prompt, user_prompt, max_output_tokens, timeout)
        else:
            raise RuntimeError(f"unhandled provider {spec.provider}")
        return ProviderResult("ok", text)
    except Exception as exc:
        if isinstance(exc, urllib.error.HTTPError):
            detail = exc.read().decode(errors="replace")
            text = f"{type(exc).__name__}: {exc}\n\n{detail}"
        else:
            text = traceback.format_exc()
        return ProviderResult("error", text)


def call_openai(
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    timeout: int,
) -> str:
    key = os.environ["OPENAI_API_KEY"]
    body = {
        "model": model,
        "input": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_output_tokens": max_output_tokens,
    }
    data = post_json(
        os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/responses",
        body,
        {
            "authorization": f"Bearer {key}",
            "content-type": "application/json",
        },
        timeout,
    )
    text = data.get("output_text")
    if isinstance(text, str) and text.strip():
        return text
    return "\n".join(_collect_text(data)).strip()


def call_anthropic(
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    timeout: int,
) -> str:
    key = os.environ["ANTHROPIC_API_KEY"]
    body = {
        "model": model,
        "max_tokens": max_output_tokens,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    data = post_json(
        "https://api.anthropic.com/v1/messages",
        body,
        {
            "content-type": "application/json",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        },
        timeout,
    )
    return "\n".join(
        part.get("text", "")
        for part in data.get("content", [])
        if part.get("type") == "text"
    ).strip()


def call_gemini(
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    timeout: int,
) -> str:
    key = os.environ.get("GOOGLE_GEMINI_API_KEY") or os.environ["GEMINI_API_KEY"]
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": system_prompt + "\n\n" + user_prompt}],
            }
        ],
        "generationConfig": {
            "maxOutputTokens": max_output_tokens,
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    data = post_json(url, body, {"content-type": "application/json"}, timeout)
    pieces = []
    for candidate in data.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            if "text" in part:
                pieces.append(part["text"])
    finish = data.get("candidates", [{}])[0].get("finishReason", "")
    suffix = f"\n\n[Gemini finishReason: {finish}]" if finish else ""
    return "\n".join(pieces).strip() + suffix


def post_json(url: str, body: dict[str, Any], headers: dict[str, str], timeout: int) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def _collect_text(value: Any) -> list[str]:
    if isinstance(value, dict):
        pieces = []
        for key, child in value.items():
            if key == "text" and isinstance(child, str):
                pieces.append(child)
            else:
                pieces.extend(_collect_text(child))
        return pieces
    if isinstance(value, list):
        pieces = []
        for child in value:
            pieces.extend(_collect_text(child))
        return pieces
    return []
