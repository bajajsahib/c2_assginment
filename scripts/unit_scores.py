"""Debug: show best sentence scores for chosen questions (used to tune UNIT_MIN_SCORE)."""
import json
import os
import sys
import tempfile

os.environ.setdefault("SKA_AUDIT_LOG", tempfile.mkdtemp() + "/audit.jsonl")
from ska.agent import split_units
from ska.auth import Principal
from ska.service import KnowledgeService

svc = KnowledgeService.build()
Q = json.load(open("eval/questions.json"))
P = {"hr": Principal("t", "hr"), "finance": Principal("t", "finance"), "general": Principal("t", "general")}
rows = [(q["id"], q["key"], q["question"]) for q in Q["answerable"]] + \
       [(q["id"], q["keys"][0], q["question"]) for q in Q["refusals"]]
for i, key, q in rows:
    if i not in {int(x) for x in sys.argv[1:]}:
        continue
    hits = svc.search(P[key], q, 5)
    units = [u for h in hits for u in split_units(h.chunk.text)]
    sc = svc.index.score_texts(q, units)
    best = sorted(zip(sc, units), reverse=True)[:2]
    print(i, q, [(round(s, 1), u[:80]) for s, u in best])
