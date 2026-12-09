"""Minimal Ollama client: JSON-mode chat with a timeout. Returns None on any failure
so every caller has a non-LLM fallback."""
import json
import logging
import time
from typing import Optional

import httpx

from app import config

log = logging.getLogger("warmline.llm")
_status_cache: dict = {"at": 0.0, "ok": False}
_active = {"model": config.OLLAMA_MODEL}


def active_model() -> str:
    return _active["model"]


def available() -> bool:
    """True if LLM is enabled, Ollama answers, and the model is pulled. Cached 30 s."""
    if not config.LLM_ENABLED:
        return False
    now = time.time()
    if now - _status_cache["at"] < 30:
        return _status_cache["ok"]
    ok = False
    try:
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=2)
        names = {m.get("name", "") for m in r.json().get("models", [])}
        want = config.OLLAMA_MODEL
        ok = want in names or f"{want}:latest" in names
        if ok:
            _active["model"] = want
        elif names:
            # Configured model not pulled: use whatever model is available rather than failing.
            _active["model"] = sorted(names)[0]
            ok = True
            log.warning("Model %s is not pulled; falling back to %s", want, _active["model"])
        else:
            log.warning("Ollama is up but no models are pulled")
    except Exception as e:  # noqa: BLE001
        log.info("Ollama not reachable: %s", e)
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


def chat_json(system: str, user: str, temperature: float = 0.3, timeout: Optional[float] = None) -> Optional[dict]:
    if not available():
        return None
    payload = {
        "model": _active["model"],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "format": "json",
        "stream": False,
        "options": {"temperature": temperature},
    }
    try:
        t0 = time.time()
        r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=timeout or config.LLM_TIMEOUT)
        r.raise_for_status()
        content = r.json().get("message", {}).get("content", "")
        log.info("LLM call took %.1fs", time.time() - t0)
        data = _parse_json(content)
        if not isinstance(data, dict):
            log.warning("LLM returned non-JSON: %.200s", content)
            return None
        return data
    except Exception as e:  # noqa: BLE001
        log.warning("LLM call failed: %s", e)
        return None
