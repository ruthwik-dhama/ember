# AI-assisted: drafted with Claude (Anthropic); see README "Use of AI".
"""Claude calls for the agents lane (Red seeds, "why this fire is dangerous"). Owner: Kartavya.

Lookup order for every call: on-disk cache -> live Claude call (if a key is set and not offline) -> None.
Callers always have a template fallback, so the demo works with no key and no network.

  EMBER_OFFLINE=1   never call the API (cache only)
  EMBER_MODEL       model id (default claude-opus-5-5)

Cache files live in agents/llm_cache/<sha256>.json and are committed so offline demo mode replays them.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional

CACHE_DIR = Path(__file__).resolve().parent / "llm_cache"
DEFAULT_MODEL = "claude-opus-5-5"


def model() -> str:
    return os.environ.get("EMBER_MODEL", DEFAULT_MODEL)


def offline() -> bool:
    return os.environ.get("EMBER_OFFLINE") == "1" or not os.environ.get("ANTHROPIC_API_KEY")


def _key(system: str, prompt: str, schema: dict) -> str:
    blob = json.dumps({"m": model(), "s": system, "p": prompt, "f": schema}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:32]


def complete_json(system: str, prompt: str, schema: dict) -> Optional[dict]:
    """Structured-output call. Returns the parsed JSON object, or None if unavailable (offline/error/refusal)."""
    path = CACHE_DIR / f"{_key(system, prompt, schema)}.json"
    if path.exists():
        try:
            return json.loads(path.read_text())["output"]
        except (ValueError, KeyError):
            pass
    if offline():
        return None
    try:
        import anthropic

        client = anthropic.Anthropic()
        resp = client.messages.create(
            model=model(),
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
        if resp.stop_reason != "end_turn":
            return None
        text = next(b.text for b in resp.content if b.type == "text")
        out = json.loads(text)
    except Exception:  # noqa: BLE001 - any failure falls back to templates; the demo must not crash
        return None
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps({"model": model(), "prompt": prompt, "output": out}, indent=2) + "\n")
    return out
