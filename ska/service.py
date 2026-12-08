"""Knowledge service: the one place where access control is enforced.

The REST API, the MCP server and the agent all call these methods. Each method receives a
Principal built from the API key. The team is never read from a question or a tool argument.
"""
from __future__ import annotations

from . import config
from .audit import AuditLog
from .auth import KeyStore, Principal
from .index import Hit, HybridIndex
from .ingest import Chunk, Corpus, load_corpus

MAX_QUERY_CHARS = 1000


class Unauthorized(Exception):
    pass


class KnowledgeService:
    def __init__(self, corpus: Corpus, index: HybridIndex, keys: KeyStore, audit: AuditLog):
        self.corpus, self.index, self.keys, self.audit = corpus, index, keys, audit
        self._sections: dict[tuple[str, str], Chunk] = {
            (c.doc_id, c.section_id): c for c in corpus.chunks()
        }

    @classmethod
    def build(cls, granularity: str | None = None) -> "KnowledgeService":
        corpus = load_corpus(config.DOCS_DIR, granularity or config.GRANULARITY)
        return cls(corpus, HybridIndex(corpus.chunks()), KeyStore(config.KEYS_FILE),
                   AuditLog(config.AUDIT_LOG))

    # ---- authentication ------------------------------------------------------------------
    def authenticate(self, raw_key: str | None, tool: str, query: str = "") -> Principal:
        p = self.keys.authenticate(raw_key)
        if p is None:
            self.audit.record(team="-", key_id="-", tool=tool, query=query, outcome="denied_401")
            raise Unauthorized()
        return p

    # ---- tools ---------------------------------------------------------------------------
    def search(self, p: Principal, query: str, top_k: int = config.DEFAULT_TOP_K,
               tool: str = "search_knowledge") -> list[Hit]:
        query = (query or "")[:MAX_QUERY_CHARS]
        top_k = max(1, min(int(top_k), 10))
        hits = [h for h in self.index.search(query, p.allowed_teams, top_k)
                if h.score >= config.MIN_RELEVANCE]
        self.audit.record(team=p.team, key_id=p.key_id, tool=tool, query=query,
                          outcome=f"ok:{len(hits)}" if hits else "not_found")
        return hits

    def get_section(self, p: Principal, doc_id: str, section_id: str) -> Chunk | None:
        """Returns None for a missing section AND for a restricted one: callers cannot tell."""
        chunk = self._sections.get((str(doc_id)[:200], str(section_id)[:200]))
        visible = chunk is not None and chunk.team in p.allowed_teams
        self.audit.record(team=p.team, key_id=p.key_id, tool="get_document_section",
                          query=f"{str(doc_id)[:100]}/{str(section_id)[:100]}",
                          outcome="ok" if visible else "not_found")
        return chunk if visible else None

    def list_sources(self, p: Principal, tool: str = "list_sources") -> list[dict]:
        out = [
            {"doc_id": d.doc_id, "title": d.title, "team": d.team, "version": d.version,
             "date": d.date, "section_count": len(d.sections),
             "sections": [c.section_id for c in d.sections]}
            for d in self.corpus.docs.values() if d.team in p.allowed_teams
        ]
        out.sort(key=lambda x: x["title"])
        self.audit.record(team=p.team, key_id=p.key_id, tool=tool, query="",
                          outcome=f"ok:{len(out)}")
        return out
