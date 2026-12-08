"""Optional LLM access. Returns None when no key is set or the call fails, so every agent node
has a deterministic fallback and the system works offline."""
from __future__ import annotations

from . import config

_client = None


def available() -> bool:
    return bool(config.ANTHROPIC_API_KEY)


def complete(system: str, user: str, max_tokens: int = 400) -> str | None:
    global _client
    if not available():
        return None
    try:
        if _client is None:
            import anthropic
            _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY, timeout=30)
        msg = _client.messages.create(
            model=config.LLM_MODEL, max_tokens=max_tokens, temperature=0,
            system=system, messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
    except Exception:  # network, auth, rate limit: fall back to deterministic nodes
        return None
