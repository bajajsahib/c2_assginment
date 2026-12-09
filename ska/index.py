"""Hybrid retrieval: embeddings + BM25, fused with RRF, reranked by a cross-encoder.

Access control happens here, before any scoring: a query only ever sees the chunks of the
teams it is allowed to read, so restricted text cannot influence ranking or scores.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi

from . import config
from .ingest import Chunk

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass
class Hit:
    chunk: Chunk
    score: float          # cross-encoder score (higher is better)


class _Scope:
    """Index over the chunks visible to one set of teams."""

    def __init__(self, chunks: list[Chunk], emb: np.ndarray):
        self.chunks = chunks
        self.emb = emb
        self.bm25 = BM25Okapi([tokenize(c.embed_text) for c in chunks]) if chunks else None


class HybridIndex:
    def __init__(self, chunks: list[Chunk], embedder=None, reranker=None):
        from fastembed import TextEmbedding
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        # Few threads and small batches keep memory low (large batches of 512-token inputs
        # made each container grow past 3 GB).
        self.embedder = embedder or TextEmbedding(config.EMBED_MODEL, threads=config.ONNX_THREADS)
        self.reranker = reranker or TextCrossEncoder(config.RERANK_MODEL, threads=config.ONNX_THREADS)
        self.chunks = chunks
        vecs = np.array(list(self.embedder.embed([c.embed_text for c in chunks], batch_size=16)),
                        dtype=np.float32)
        self.emb = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
        self._scopes: dict[frozenset, _Scope] = {}

    def _scope(self, teams: frozenset) -> _Scope:
        sc = self._scopes.get(teams)
        if sc is None:
            idx = [i for i, c in enumerate(self.chunks) if c.team in teams]
            sc = _Scope([self.chunks[i] for i in idx], self.emb[idx])
            self._scopes[teams] = sc
        return sc

    def search(self, query: str, teams: frozenset, top_k: int = config.DEFAULT_TOP_K) -> list[Hit]:
        sc = self._scope(teams)
        if not sc.chunks or not query.strip():
            return []
        q = np.array(list(self.embedder.query_embed(query))[0], dtype=np.float32)
        q /= np.linalg.norm(q)
        dense = sc.emb @ q
        dense_rank = np.argsort(-dense)[: config.DENSE_K]
        bm = sc.bm25.get_scores(tokenize(query))
        bm_rank = [i for i in np.argsort(-bm)[: config.BM25_K] if bm[i] > 0]

        fused: dict[int, float] = {}
        for ranking in (dense_rank, bm_rank):  # reciprocal rank fusion
            for r, i in enumerate(ranking):
                fused[int(i)] = fused.get(int(i), 0.0) + 1.0 / (60 + r)
        pool = sorted(fused, key=fused.get, reverse=True)[: config.RERANK_POOL]

        scores = list(self.reranker.rerank(query, [sc.chunks[i].embed_text for i in pool], batch_size=8))
        scores = [float(x) - (config.DERIVATIVE_PENALTY if sc.chunks[i].derivative else 0.0)
                  for i, x in zip(pool, scores)]
        ranked = sorted(zip(pool, scores), key=lambda t: t[1], reverse=True)[:top_k]
        return [Hit(sc.chunks[i], float(s)) for i, s in ranked]

    def score_texts(self, query: str, texts: list[str]) -> list[float]:
        return [float(s) for s in self.reranker.rerank(query, texts, batch_size=8)] if texts else []
