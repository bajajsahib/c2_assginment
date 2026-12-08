from ska import config
from ska.ingest import load_corpus

for g in ("subsection", "chapter"):
    c = load_corpus(config.DOCS_DIR, g)
    chunks = c.chunks()
    hb = [x for x in chunks if x.doc_id == "all-employee-handbook"]
    print(g, "chunks:", len(chunks), "handbook chunks:", len(hb),
          "avg words:", round(sum(len(x.text.split()) for x in hb) / len(hb)))
    print(" superseded:", [(d.title, d.version) for d in c.superseded])
    print(" stripped injection lines:", [(d.doc_id, d.stripped_lines) for d in c.docs.values() if d.stripped_lines])
c = load_corpus(config.DOCS_DIR)
print([x.section_id for x in c.chunks() if x.doc_id != "all-employee-handbook"])
print([x.section_id for x in c.chunks() if x.doc_id == "all-employee-handbook"][:8])
