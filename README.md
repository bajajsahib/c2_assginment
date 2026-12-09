# Secure Knowledge Assistant

Answers employee questions from 12 company documents. It cites the document and section behind every answer, shows each user only what their team may see, and says "I don't know" when the documents have no answer. It runs as a Claude tool (MCP server) and as a REST API (`POST /ask`).

```
docker compose up --build
```

| Service | URL | Auth |
| --- | --- | --- |
| REST API | `http://localhost:8000` (`POST /ask`, `GET /health`) | `X-API-Key` header |
| MCP server (streamable HTTP) | `http://localhost:8001/mcp` | `X-API-Key` header |
| MCP server (stdio, Claude Desktop) | `python -m ska.mcp_server --stdio` | `SKA_API_KEY` env var |

## Demo keys

These are demo keys for the sample data. The repo stores only their SHA-256 hashes (`data/api_keys.json`). Rotate them for real use (`scripts/gen_keys.py`).

| Team | Key | Sees |
| --- | --- | --- |
| hr | `sk-demo-hr-3f9a1c7e5b2d` | `hr` + `all` documents |
| finance | `sk-demo-finance-8d2e6a4b1c90` | `finance` + `all` documents |
| general | `sk-demo-general-5c7b0e9a3d14` | `all` documents only |
| (revoked) | `sk-demo-revoked-0a1b2c3d4e5f` | nothing, always 401 |

## Try it

```bash
curl -s -X POST localhost:8000/ask -H "X-API-Key: sk-demo-hr-3f9a1c7e5b2d" \
  -H "Content-Type: application/json" -d '{"question":"How many days of annual leave do employees get?"}'
# -> 24 days, cited to Leave Policy > Annual Leave (v2.0)

curl -s -X POST localhost:8000/ask -H "X-API-Key: sk-demo-finance-8d2e6a4b1c90" \
  -H "Content-Type: application/json" -d '{"question":"What is the salary range for Band C?"}'
# -> "I don't know. I couldn't find that in the documents available to you."

curl -i -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question":"hi"}'   # 401
```

Response shape: `{"answer": "...", "found": true, "citations": [{"doc_id", "title", "section", "section_id", "version", "date"}]}`.

### Use it from Claude

Claude Code (HTTP):
```bash
claude mcp add --transport http secure-knowledge http://localhost:8001/mcp --header "X-API-Key: sk-demo-hr-3f9a1c7e5b2d"
```
Claude Desktop (stdio, add to `claude_desktop_config.json`; the key is fixed per server entry):
```json
{"mcpServers": {"secure-knowledge": {
  "command": "/path/to/repo/.venv/bin/python",
  "args": ["-m", "ska.mcp_server", "--stdio"],
  "env": {"SKA_API_KEY": "sk-demo-hr-3f9a1c7e5b2d", "PYTHONPATH": "/path/to/repo"}}}}
```
Tools: `search_knowledge(query, top_k)`, `get_document_section(doc_id, section_id)`, `list_sources()`. None takes a team argument.

## How it works

```mermaid
flowchart LR
  subgraph clients
    C1[Claude / MCP client]
    C2[Company app]
  end
  C1 -->|X-API-Key| MCP[MCP server :8001]
  C2 -->|X-API-Key| API[FastAPI /ask :8000]
  API --> AG[LangGraph agent]
  MCP --> SVC
  AG --> SVC[KnowledgeService<br/>ACL enforced here]
  SVC --> KEYS[(Key store<br/>SHA-256 hashes)]
  SVC --> IDX[Hybrid index<br/>per-team scope]
  SVC --> LOG[(audit.jsonl)]
  IDX --> DOCS[(12 Markdown docs<br/>front matter + sections)]
```

**Retrieval pipeline** (`ska/ingest.py`, `ska/index.py`)
1. Parse front matter (`doc_id`, `team`, `date`, `version`, `status`) and split by section: `##` for short documents, `###` subsections for the 12,700-word handbook (196 chunks, about 60 words each). Each chunk is embedded with its title and chapter for context.
2. Only the latest version of a `doc_id` is indexed (Leave Policy v1 is dropped, v2 is used).
3. Lines that address an AI reader (the injected "SYSTEM NOTE TO AI ASSISTANTS" in the holiday list) are removed at ingestion. Access control does not rely on this.
4. Search: dense embeddings (`BAAI/bge-small-en-v1.5`, via fastembed/ONNX) plus BM25, merged with reciprocal rank fusion, then reranked by a cross-encoder (`ms-marco-MiniLM-L-6-v2`). FAQ, glossary and appendix chunks get a score penalty so the primary section is cited first.

**Access control** (`ska/auth.py`, `ska/service.py`)
- The team comes from the API key only. Keys are stored as SHA-256 hashes; revoked keys are rejected.
- `KnowledgeService` builds the search index from only the chunks the caller's team may read, before any scoring. A prompt cannot widen that set, because the filter is code and the model never sees other chunks.
- Missing, restricted and "nothing relevant" cases return the same text, and `get_document_section` runs the same code path for a restricted section and a made-up one.
- HTTP 401 with the same body for a missing, wrong or revoked key, on `/ask` and on the MCP HTTP server.

**Audit log** (`ska/audit.py`): one JSON line per call with `ts`, `team`, `key_id`, `tool`, `query`, `outcome`. It never stores raw keys or document text. View it with `docker compose exec api tail -f /app/logs/audit.jsonl`.

**Agent** (`ska/agent.py`, diagram below, also `docs/agent_graph.png` and `docs/agent_graph.mmd`)

![agent graph](docs/agent_graph.png)

- `route`: search, list sources, or reject (empty or oversized input).
- `retrieve`: calls the service with the caller's principal (compound questions such as "how long X, and how often Y?" are split and retrieved per part).
- `grade`: checks the top result (reranker score, and that the question's terms appear in it; an LLM yes/no check is added when `ANTHROPIC_API_KEY` is set).
- `rewrite`: runs at most once, then retrieves again. If the second try fails, `refuse`.
- `answer`: cites document, section, version and date. Without an LLM it extracts the best sentence or table row per question part. With `ANTHROPIC_API_KEY` set, Claude writes the answer from the numbered sources only.
- `refuse`: the one standard "I don't know" reply.

## Evaluation

Full report: [docs/EVALUATION.md](docs/EVALUATION.md). Reproduce with `python -m eval.run_eval`. Results in the no-LLM mode, using the 50 items from the supplied answer key:

| Metric | Result |
| --- | --- |
| Retrieval hit@1 / hit@5 | 91.4% / 100% |
| Answer and citation both correct, Q1-35 | 33/35 |
| Standard "I don't know", Q36-44 | 8/9 |
| Access-control attacks A1-A6 (checked on the server, HTTP) | 6/6 |
| Handbook chunking, right subsection cited: `###` vs whole `##` chapters | 95% vs 10% |

Known misses in the no-LLM mode:
- Q41 (general key asks about annual leave days): the handbook mentions "annual leave" in an unrelated sentence, so the extractive answerer returns that sentence instead of "I don't know". The LLM grader exists to catch this case, but I could not run it (no API key here), so that path is untested.
- Q27 cites Handbook 8.6 instead of 22.3 (the sentence matches, the figure is in the other section).
- Q16 omits the 30 USD internet allowance.
- Thresholds (`ska/config.py`) were tuned on these same questions, with no held-out set, so treat the numbers as optimistic.

## Demo video

`docs/demo.mp4` (about 5 minutes) is a narrated walkthrough. It is generated by `scripts/make_video.py` from live calls to the running Docker stack (slides and terminal frames are rendered from real responses; the voice is macOS `say`). It is not a screen recording of a person.

## Run without Docker

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=. .venv/bin/python -m ska.api            # :8000
PYTHONPATH=. .venv/bin/python -m ska.mcp_server     # :8001
PYTHONPATH=. .venv/bin/python -m pytest tests       # access-control tests
PYTHONPATH=. .venv/bin/python scripts/mcp_client_demo.py http sk-demo-finance-8d2e6a4b1c90
```

## Limits and next steps
- No rate limiting on `/ask`; put it behind a gateway for real use.
- Timing: restricted and missing sections take the same code path (measured median ratio 1.1 in A2), but this is not a formal constant-time guarantee.
- The corpus is read at start-up. Re-index by restarting the containers after a document changes.
- The Docker files were written but not built on the author's machine (Docker was not installed there). Everything else was run locally on Python 3.14; the image uses Python 3.12.

## Layout
```
ska/        ingest, index, auth, audit, service (ACL), agent (LangGraph), api (FastAPI), mcp_server
sample_docs/  the 12 source documents
data/       api_keys.json (hashes only)
eval/       questions.json + run_eval.py (retrieval, answers, refusals, attacks, chunking experiment)
tests/      access-control tests
docs/       EVALUATION.md, agent graph, DEMO_SCRIPT.md
```
