"""Minimal LLM client: JSON-mode chat with a timeout. Returns None on any failure
so every caller has a non-LLM fallback.

Two providers, picked by LLM_PROVIDER:
  ollama  local Ollama (default; zero cost, no key)
  openai  any OpenAI-compatible endpoint, e.g. Groq's free tier serving open-weight
          models, for a hosted demo where Ollama cannot run
"""
import json
import logging
import time
from typing import Optional

import httpx

from app import config

log = logging.getLogger("warmline.llm")
_status_cache: dict = {"at": 0.0, "ok": False}


def _headers() -> dict:
    return {"Authorization": f"Bearer {config.OPENAI_API_KEY}"} if config.OPENAI_API_KEY else {}


def _check() -> bool:
    if config.LLM_PROVIDER == "openai":
        r = httpx.get(f"{config.OPENAI_BASE_URL}/models", headers=_headers(), timeout=5)
        r.raise_for_status()
        names = {m.get("id", "") for m in r.json().get("data", [])}
        ok = not names or config.OPENAI_MODEL in names
        if not ok:
            log.warning("Model %s not offered by %s (have: %s)", config.OPENAI_MODEL, config.OPENAI_BASE_URL, sorted(names))
        return ok
    r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=2)
    names = {m.get("name", "") for m in r.json().get("models", [])}
    want = config.OLLAMA_MODEL
    ok = want in names or f"{want}:latest" in names
    if not ok:
        log.warning("Ollama is up but model %s is not pulled (have: %s)", want, sorted(names))
    return ok


def available() -> bool:
    """True if the LLM is enabled, reachable, and the model exists. Cached 30 s."""
    if not config.LLM_ENABLED:
        return False
    now = time.time()
    if now - _status_cache["at"] < 30:
        return _status_cache["ok"]
    ok = False
    try:
        ok = _check()
    except Exception as e:  # noqa: BLE001
        log.info("LLM (%s) not reachable: %s", config.LLM_PROVIDER, e)
    _status_cache.update(at=now, ok=ok)
    return ok


def _parse_json(text: str) -> Optional[dict]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None


def _call(system: str, user: str, temperature: float, timeout: float) -> str:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if config.LLM_PROVIDER == "openai":
        payload = {"model": config.OPENAI_MODEL, "messages": messages, "temperature": temperature,
                   "response_format": {"type": "json_object"}}
        url = f"{config.OPENAI_BASE_URL}/chat/completions"
        r = httpx.post(url, json=payload, headers=_headers(), timeout=timeout)
        if r.status_code == 429:  # free-tier rate limit: wait once, then let the caller fall back
            time.sleep(min(float(r.headers.get("retry-after", "2") or 2), 5))
            r = httpx.post(url, json=payload, headers=_headers(), timeout=timeout)
        r.raise_for_status()
        return r.json()["choices"][0]["message"].get("content") or ""
    payload = {"model": config.OLLAMA_MODEL, "messages": messages, "format": "json", "stream": False,
               "options": {"temperature": temperature}}
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json().get("message", {}).get("content", "")


def chat_json(system: str, user: str, temperature: float = 0.3, timeout: Optional[float] = None) -> Optional[dict]:
    if not available():
        return None
    try:
        t0 = time.time()
        content = _call(system, user, temperature, timeout or config.LLM_TIMEOUT)
        log.info("LLM call (%s) took %.1fs", config.LLM_MODEL, time.time() - t0)
        data = _parse_json(content)
        if not isinstance(data, dict):
            log.warning("LLM returned non-JSON: %.200s", content)
            return None
        return data
    except Exception as e:  # noqa: BLE001
        log.warning("LLM call failed: %s", e)
        return None
