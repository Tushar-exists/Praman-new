import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import bm25s
import numpy as np

from .data import Passage


class Index:
    def __init__(self, passages: list[Passage], vectors: np.ndarray, words: bm25s.BM25):
        self.passages = passages
        self.vectors = vectors
        self.words = words
        ids = "".join(p.id for p in passages)
        self.version = hashlib.sha256(ids.encode() + vectors.tobytes()).hexdigest()[:12]

    @classmethod
    def build(cls, passages: list[Passage], embedder) -> "Index":
        return cls._from(passages, embedder.passages([f"{p.title}. {p.text}" for p in passages]))

    def with_passages(self, added: list[Passage], embedder) -> "Index":
        """Only the new passages are embedded. Word search is rebuilt, which is cheap."""
        if not self.passages:
            return Index.build(added, embedder)
        new = embedder.passages([f"{p.title}. {p.text}" for p in added])
        return self._from(self.passages + added, np.concatenate([self.vectors, new]))

    def without(self, title: str) -> "Index":
        keep = [i for i, p in enumerate(self.passages) if p.title != title]
        return self._from([self.passages[i] for i in keep], self.vectors[keep])

    @classmethod
    def _from(cls, passages: list[Passage], vectors: np.ndarray) -> "Index":
        words = bm25s.BM25()
        if passages:
            words.index(_tokens([f"{p.title}. {p.text}" for p in passages]), show_progress=False)
        return cls(passages, vectors, words)

    @classmethod
    def empty(cls) -> "Index":
        return cls([], np.zeros((0, 0), dtype="float32"), bm25s.BM25())

    def places(self) -> list[list[float]]:
        """Three numbers for each passage, so that passages about similar things sit together."""
        if len(self.passages) < 4:
            return [[float(i), 0.0, 0.0] for i in range(len(self.passages))]
        centred = self.vectors - self.vectors.mean(axis=0)
        axes = np.linalg.svd(centred, full_matrices=False)[2][:3]
        points = centred @ axes.T
        return np.round(points / np.abs(points).max(), 3).tolist()

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        lines = (json.dumps(asdict(p), ensure_ascii=False) for p in self.passages)
        (folder / "passages.jsonl").write_text("\n".join(lines), encoding="utf-8")
        np.save(folder / "vectors.npy", self.vectors)
        self.words.save(folder / "bm25")

    @classmethod
    def load(cls, folder: Path) -> "Index":
        lines = (folder / "passages.jsonl").read_text(encoding="utf-8").split("\n")
        passages = [Passage(**json.loads(line)) for line in lines]
        return cls(passages, np.load(folder / "vectors.npy"), bm25s.BM25.load(folder / "bm25"))

    def by_words(self, question: str, k: int) -> list[int]:
        tokens = _tokens([question])
        if not tokens[0] or not self.passages:
            return []
        found, scores = self.words.retrieve(
            tokens, k=min(k, len(self.passages)), show_progress=False
        )
        return [int(i) for i, s in zip(found[0], scores[0], strict=True) if s > 0]

    def by_meaning(self, vector: np.ndarray, k: int) -> list[int]:
        # shortcut: exact search over all vectors, about 1 ms per 20k passages.
        # Move to an approximate index such as pgvector's HNSW past a few million.
        if not self.passages:
            return []
        scores = self.vectors @ vector
        k = min(k, len(scores))
        best = np.argpartition(-scores, k - 1)[:k]
        return [int(i) for i in best[np.argsort(-scores[best])]]


def _tokens(texts: list[str]) -> list[list[str]]:
    return bm25s.tokenize(texts, stopwords="en", return_ids=False, show_progress=False)
