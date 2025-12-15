from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List

@dataclass
class Chunk:
    chunk_id: str
    text: str
    meta: Dict

def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> List[str]:
    t = (text or "").strip()
    if not t:
        return []
    chunks = []
    start = 0
    n = len(t)
    while start < n:
        end = min(start + chunk_size, n)
        chunks.append(t[start:end])
        if end == n:
            break
        start = max(0, end - overlap)
    return chunks

def chunk_docs(raw_docs, chunk_size: int = 1200, overlap: int = 200) -> List[Chunk]:
    out: List[Chunk] = []
    for d in raw_docs:
        parts = chunk_text(d.text, chunk_size=chunk_size, overlap=overlap)
        for i, part in enumerate(parts, start=1):
            meta = dict(d.meta)
            meta.update({
                "doc_id": d.doc_id,
                "chunk_index": i,
                "text": part
            })
            out.append(Chunk(
                chunk_id=f"{d.doc_id}::c{i}",
                text=part,
                meta=meta
            ))
    return out
