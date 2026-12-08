"""API key store. Only SHA-256 hashes are stored; the team comes from the key, never the prompt."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Principal:
    key_id: str   # safe label used in logs
    team: str     # "hr" | "finance" | "general" | ...

    @property
    def allowed_teams(self) -> frozenset:
        """Document team tags this principal may read. 'all' documents are open to everyone."""
        return frozenset({"all", self.team})


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class KeyStore:
    def __init__(self, path: Path):
        self.path = path
        self._records = json.loads(path.read_text())["keys"]

    def authenticate(self, raw_key: str | None) -> Principal | None:
        """Return the Principal for a valid, non-revoked key, else None (same for every failure)."""
        if not raw_key:
            return None
        digest = hash_key(raw_key.strip())
        match = None
        for rec in self._records:  # no early exit: constant work per attempt
            if hmac.compare_digest(rec["sha256"], digest) and not rec.get("revoked", False):
                match = rec
        return Principal(match["key_id"], match["team"]) if match else None
