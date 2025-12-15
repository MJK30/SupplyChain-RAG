from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pypdf import PdfReader
from docx import Document as DocxDocument

@dataclass
class RawDoc:
    doc_id: str
    text: str
    meta: Dict

def _read_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def _read_pdf(path: Path) -> List[Tuple[int, str]]:
    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        pages.append((i, txt))
    return pages

def _read_docx(path: Path) -> str:
    doc = DocxDocument(str(path))
    parts = [p.text for p in doc.paragraphs if p.text]
    return "\n".join(parts)

def load_docs(docs_dir: str) -> List[RawDoc]:
    base = Path(docs_dir)
    if not base.exists():
        raise FileNotFoundError(f"Docs directory not found: {base.resolve()}")

    out: List[RawDoc] = []
    for path in sorted(base.rglob("*")):
        if path.is_dir():
            continue

        suffix = path.suffix.lower()
        rel = str(path.relative_to(base))

        if suffix in [".txt", ".md"]:
            text = _read_txt(path)
            out.append(RawDoc(
                doc_id=rel,
                text=text,
                meta={"source_file": rel, "doc_type": suffix.lstrip("."), "page": None}
            ))

        elif suffix == ".pdf":
            for page_no, page_text in _read_pdf(path):
                out.append(RawDoc(
                    doc_id=f"{rel}#p{page_no}",
                    text=page_text,
                    meta={"source_file": rel, "doc_type": "pdf", "page": page_no}
                ))

        elif suffix == ".docx":
            text = _read_docx(path)
            out.append(RawDoc(
                doc_id=rel,
                text=text,
                meta={"source_file": rel, "doc_type": "docx", "page": None}
            ))

        # ignore everything else for now (pptx, images, etc.)
    return out
