"""Central configuration, read from environment variables."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DOCS_DIR = Path(os.getenv("SKA_DOCS_DIR", ROOT / "sample_docs"))
KEYS_FILE = Path(os.getenv("SKA_KEYS_FILE", ROOT / "data" / "api_keys.json"))
AUDIT_LOG = Path(os.getenv("SKA_AUDIT_LOG", ROOT / "logs" / "audit.jsonl"))

# "subsection" = split the handbook by ### (about 100 words), "chapter" = by ## (about 450 words)
GRANULARITY = os.getenv("SKA_GRANULARITY", "subsection")

EMBED_MODEL = os.getenv("SKA_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
RERANK_MODEL = os.getenv("SKA_RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")

DENSE_K = 20          # candidates from the embedding search
BM25_K = 20           # candidates from keyword search
RERANK_POOL = 15      # fused candidates sent to the cross-encoder
DEFAULT_TOP_K = 5

# Minimum cross-encoder score for a chunk to count as relevant (tuned in eval/).
MIN_RELEVANCE = float(os.getenv("SKA_MIN_RELEVANCE", "-1.0"))

# Optional LLM. Without ANTHROPIC_API_KEY the agent runs fully deterministic nodes.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("SKA_LLM_MODEL", "claude-haiku-4-5")

# The single reply used for "missing", "restricted" and "no relevant content".
NOT_FOUND_MESSAGE = "I don't know. I couldn't find that in the documents available to you."

# Agent grading thresholds (tuned against eval/questions.json, see docs/EVALUATION.md)
AGENT_MIN_SCORE = float(os.getenv("SKA_AGENT_MIN_SCORE", "0.0"))
MIN_COVERAGE = float(os.getenv("SKA_MIN_COVERAGE", "0.7"))
UNIT_MIN_SCORE = float(os.getenv("SKA_UNIT_MIN_SCORE", "-5.0"))
UNIT_SPREAD = float(os.getenv("SKA_UNIT_SPREAD", "1.5"))
# Score subtracted from FAQ / glossary / appendix chunks so the primary section is cited first.
DERIVATIVE_PENALTY = float(os.getenv("SKA_DERIVATIVE_PENALTY", "4.0"))
PART_SPREAD = float(os.getenv("SKA_PART_SPREAD", "1.0"))
NUM_SPREAD = float(os.getenv("SKA_NUM_SPREAD", "6.0"))
STRONG_CHUNK_SCORE = float(os.getenv("SKA_STRONG_CHUNK_SCORE", "3.0"))
ONNX_THREADS = int(os.getenv("SKA_ONNX_THREADS", "2"))
