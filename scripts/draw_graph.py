"""Render the LangGraph agent to docs/agent_graph.mmd (Mermaid) and docs/agent_graph.png."""
import os
import tempfile
from pathlib import Path

os.environ.setdefault("SKA_AUDIT_LOG", tempfile.mkdtemp() + "/a.jsonl")
from ska.agent import Agent
from ska.service import KnowledgeService

docs = Path(__file__).resolve().parent.parent / "docs"
g = Agent(KnowledgeService.build()).graph.get_graph()
(docs / "agent_graph.mmd").write_text(g.draw_mermaid())
print("wrote agent_graph.mmd")
try:
    (docs / "agent_graph.png").write_bytes(g.draw_mermaid_png())
    print("wrote agent_graph.png")
except Exception as e:  # needs network access to mermaid.ink
    print("png skipped:", e)
