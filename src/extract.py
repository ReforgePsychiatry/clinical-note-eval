"""Extraction step: one model call per note, structured JSON out.

Uses the Anthropic Messages API with a JSON-schema output config so the
response is guaranteed to parse. No PHI: notes are synthetic (see data/).
"""

from __future__ import annotations

import json
import os
import time
import urllib.request

_SCHEMA = {
    "type": "object",
    "properties": {
        "problems": {
            "type": "array",
            "items": {"type": "string"},
        },
        "medications": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "drug": {"type": "string"},
                    "dose_mg": {"type": "number"},
                    "frequency": {"type": "string"},
                },
                "required": ["drug", "dose_mg", "frequency"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["problems", "medications"],
    "additionalProperties": False,
}

_SYSTEM = (
    "You are extracting structured data from a psychiatric visit note. "
    "Return the active problem list and the current medication list. "
    "For each medication give the generic-or-brand drug name as written, the dose "
    "in milligrams as a number, and the frequency as written. Extract only what the "
    "note states. Do not infer medications or problems that are not documented."
)

_client = None


def _get_anthropic_client():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic()
    return _client


def _extract_openai(note: str, model: str) -> tuple[dict, dict]:
    api_key = os.environ["OPENAI_API_KEY"]
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": note},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "clinical_note_extraction", "strict": True, "schema": _SCHEMA},
        },
        "max_completion_tokens": 1024,
    }
    if not model.startswith(("o1", "o3", "o4", "gpt-5")):
        payload["temperature"] = 0
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_s = time.monotonic() - start
    text = data["choices"][0]["message"]["content"] or "{}"
    usage = data.get("usage", {})
    return json.loads(text), {
        "latency_s": latency_s,
        "input_tokens": usage.get("prompt_tokens", 0),
        "output_tokens": usage.get("completion_tokens", 0),
    }


def _extract_gemini(note: str, model: str) -> tuple[dict, dict]:
    api_key = os.environ["GEMINI_API_KEY"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": _SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": note}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0, "maxOutputTokens": 1024},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_s = time.monotonic() - start
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    usage = data.get("usageMetadata", {})
    return json.loads(text), {
        "latency_s": latency_s,
        "input_tokens": usage.get("promptTokenCount", 0),
        "output_tokens": usage.get("candidatesTokenCount", 0),
    }


def extract(note: str, model: str) -> tuple[dict, dict]:
    """Return (parsed_extraction, meta) where meta has latency_s and usage."""
    if model.startswith(("gpt-", "o1", "o3", "o4")):
        return _extract_openai(note, model)
    if model.startswith("gemini-"):
        return _extract_gemini(note, model)

    start = time.monotonic()
    resp = _get_anthropic_client().messages.create(
        model=model,
        max_tokens=1024,
        system=_SYSTEM,
        output_config={"format": {"type": "json_schema", "schema": _SCHEMA}},
        messages=[{"role": "user", "content": note}],
    )
    latency_s = time.monotonic() - start

    text = next((b.text for b in resp.content if b.type == "text"), "{}")
    parsed = json.loads(text)
    meta = {
        "latency_s": latency_s,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
    }
    return parsed, meta
