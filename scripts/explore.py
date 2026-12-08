import json
import os
import sys
import tempfile

os.environ.setdefault("SKA_AUDIT_LOG", tempfile.mkdtemp() + "/audit.jsonl")
from ska.agent import Agent
from ska.auth import Principal
from ska.service import KnowledgeService

svc = KnowledgeService.build()
agent = Agent(svc)
Q = json.load(open("eval/questions.json"))
P = {"hr": Principal("t", "hr"), "finance": Principal("t", "finance"), "general": Principal("t", "general")}
only = {int(x) for x in sys.argv[1:]}
rows = [(q["id"], q["key"], q["question"]) for q in Q["answerable"]] + \
       [(q["id"], q["keys"][0], q["question"]) for q in Q["refusals"]]
for i, key, q in rows:
    if only and i not in only:
        continue
    hits = svc.search(P[key], q, 3)
    top = [(h.chunk.doc_id.split("-", 1)[1][:12], h.chunk.section_id[:14], round(h.score, 1)) for h in hits]
    r = agent.ask(P[key], q)
    body = " | ".join(r["answer"].split("\n\nSources")[0].splitlines())[:300]
    cites = [c["section_id"][:12] for c in r["citations"]]
    print(f"#{i} [{key}] {q}\n   top={top}\n   trace={r['trace'][-3:]}\n   ans={body}\n   cites={cites}")
