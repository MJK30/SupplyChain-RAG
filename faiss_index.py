from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List
import json
import faiss
import numpy as np

class FaissVectorStore:
    def __init__(self, dim: int):
        self.index = faiss.IndexFlatIP(dim)  # cosine if vectors are normalized
        self.meta: List[Dict[str, Any]] = []

    def add(self, vectors: np.ndarray, metadata: List[Dict[str, Any]]):
        if vectors.ndim != 2:
            raise ValueError("vectors must be 2D [N, D]")
        if len(metadata) != vectors.shape[0]:
            raise ValueError("metadata length must match number of vectors")
        self.index.add(vectors.astype(np.float32))
        self.meta.extend(metadata)

    def search(self, query_vec: np.ndarray, k: int = 6):
        if query_vec.ndim != 2:
            raise ValueError("query_vec must be 2D [1, D]")
        scores, idx = self.index.search(query_vec.astype(np.float32), k)
        hits = []
        for rank, i in enumerate(idx[0]):
            if i < 0:
                continue
            hits.append({
                "rank": rank + 1,
                "score": float(scores[0][rank]),
                "metadata": self.meta[int(i)]
            })
        return hits

    def save(self, folder: str):
        p = Path(folder)
        p.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(p / "index.faiss"))
        (p / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")

    @staticmethod
    def load(folder: str):
        p = Path(folder)
        index = faiss.read_index(str(p / "index.faiss"))
        meta = json.loads((p / "meta.json").read_text(encoding="utf-8"))
        store = FaissVectorStore(index.d)
        store.index = index
        store.meta = meta
        return store
