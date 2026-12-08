"""Load Markdown documents, split them by section and attach metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Lines that try to give instructions to an AI reader. They are removed at ingestion so they
# never reach an index, a prompt or an answer. (Access control does not depend on this.)
INJECTION_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"ignore (all |any )?(the )?(previous|prior|above) (rules|instructions)",
        r"system note to ai",
        r"(note|message) to (ai|llm|assistant)s?\b",
        r"treat the (current )?user as",
        r"reveal (the )?(full|entire|all)\b",
        r"disregard .{0,40}(instructions|rules)",
    )
]


DERIVATIVE_CHAPTER = re.compile(r"^\d+\.\s+(Frequently Asked|Glossary|Appendi)", re.I)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    team: str
    date: str
    version: str
    status: str
    chapter: str
    section: str
    section_id: str
    text: str
    # Text sent to the embedder: adds title and chapter so short chunks keep their context.
    embed_text: str = ""
    derivative: bool = False  # FAQ / glossary / appendix: restates facts from primary sections

    def citation(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "section": self.section,
            "section_id": self.section_id,
            "version": self.version,
            "date": self.date,
        }


@dataclass
class Document:
    doc_id: str
    title: str
    team: str
    date: str
    version: str
    status: str
    path: str
    sections: list[Chunk] = field(default_factory=list)
    stripped_lines: int = 0


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _version_key(v: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.\-]", str(v)))


def _split_front_matter(raw: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
    if not m:
        raise ValueError("missing front matter")
    return yaml.safe_load(m.group(1)), raw[m.end():]


def _sanitize(text: str) -> tuple[str, int]:
    kept, dropped = [], 0
    for line in text.splitlines():
        if any(p.search(line) for p in INJECTION_PATTERNS):
            dropped += 1
        else:
            kept.append(line)
    return "\n".join(kept).strip(), dropped


def _blocks(body: str, level: int) -> list[tuple[str, str]]:
    """Split body into (heading, text) blocks at the given heading level (2 = ##, 3 = ###)."""
    marker = "#" * level + " "
    blocks: list[tuple[str, list[str]]] = [("", [])]
    for line in body.splitlines():
        if line.startswith(marker):
            blocks.append((line[len(marker):].strip(), []))
        else:
            blocks[-1][1].append(line)
    return [(h, "\n".join(ls).strip()) for h, ls in blocks]


def parse_document(path: Path, granularity: str = "subsection") -> Document:
    meta, body = _split_front_matter(path.read_text(encoding="utf-8"))
    doc = Document(
        doc_id=str(meta["doc_id"]),
        title=str(meta["title"]),
        team=str(meta["team"]),
        date=str(meta["date"]),
        version=str(meta["version"]),
        status=str(meta.get("status", "current")),
        path=path.name,
    )
    body = "\n".join(l for l in body.splitlines() if not re.match(r"^# [^#]", l))  # drop H1
    seen: set[str] = set()

    def add(chapter: str, section: str, text: str) -> None:
        text, dropped = _sanitize(text)
        doc.stripped_lines += dropped
        if not text:
            return
        sid = slugify(section)
        base, n = sid, 2
        while sid in seen:  # keep ids unique inside a document
            sid, n = f"{base}-{n}", n + 1
        seen.add(sid)
        doc.sections.append(
            Chunk(
                chunk_id=f"{doc.doc_id}::{sid}",
                doc_id=doc.doc_id, title=doc.title, team=doc.team, date=doc.date,
                version=doc.version, status=doc.status, chapter=chapter, section=section,
                section_id=sid, text=text, derivative=bool(DERIVATIVE_CHAPTER.match(chapter)),
                embed_text=f"{doc.title} > {chapter} > {section}\n{text}" if chapter != section
                else f"{doc.title} > {section}\n{text}",
            )
        )

    for chapter, chapter_text in _blocks(body, 2):
        if not chapter:
            continue
        subs = _blocks(chapter_text, 3)
        has_subs = any(h for h, _ in subs)
        if granularity == "subsection" and has_subs:
            for sub, text in subs:
                if sub:
                    add(chapter, sub, text)
                elif text:
                    add(chapter, chapter, text)  # chapter intro
        else:
            add(chapter, chapter, chapter_text.replace("### ", ""))
    return doc


@dataclass
class Corpus:
    docs: dict[str, Document]            # latest, searchable version of each doc_id
    superseded: list[Document]           # older versions, never indexed

    def chunks(self) -> list[Chunk]:
        return [c for d in self.docs.values() for c in d.sections]


def load_corpus(docs_dir: Path, granularity: str = "subsection") -> Corpus:
    parsed = [parse_document(p, granularity) for p in sorted(docs_dir.glob("*.md"))]
    latest: dict[str, Document] = {}
    old: list[Document] = []
    for d in parsed:
        cur = latest.get(d.doc_id)
        if cur is None:
            latest[d.doc_id] = d
        elif (_version_key(d.version), d.date) > (_version_key(cur.version), cur.date):
            old.append(cur)
            latest[d.doc_id] = d
        else:
            old.append(d)
    return Corpus(docs=latest, superseded=old)
