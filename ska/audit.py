"""Append-only JSONL audit log. Never records raw keys or document text."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

_lock = threading.Lock()
_MAX_QUERY = 300


class AuditLog:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, *, team: str, key_id: str, tool: str, query: str, outcome: str) -> None:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "team": team,
            "key_id": key_id,
            "tool": tool,
            "query": (query or "")[:_MAX_QUERY],
            "outcome": outcome,   # e.g. "ok:3", "not_found", "denied_401"
        }
        with _lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
