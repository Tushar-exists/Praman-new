"""The models. All are multilingual and run on a CPU."""

import threading
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

EMBEDDER = "intfloat/multilingual-e5-small"
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
READER = "deepset/xlm-roberta-large-squad2"
MAX_TOKENS = 512  # the most these models can read at once
MAX_ANSWER_TOKENS = 30


class Embedder:
    """Text to vectors. The model was trained with these two prefixes, and needs them."""

    name = EMBEDDER

    def __init__(self):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(EMBEDDER, device="cpu")
        self._lock = threading.Lock()  # a tokenizer can't be used by two requests at once

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {t}" for t in texts])

    def question(self, text: str) -> np.ndarray:
        return self._encode([f"query: {text}"])[0]

    def _encode(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            return self._model.encode(
                texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
            )


class Reranker:
    def __init__(self):
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(RERANKER, max_length=MAX_TOKENS, device="cpu")
        self._lock = threading.Lock()

    def scores(self, question: str, texts: list[str]) -> list[float]:
        with self._lock:
            pairs = [(question, t) for t in texts]
            return [float(s) for s in self._model.predict(pairs, show_progress_bar=False)]


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    score: float  # how much likelier these words are than "no answer here"


class Reader:
    """Marks the exact words that answer a question. It can only quote, so it can't invent."""

    def __init__(self):
        import torch
        from transformers import AutoModelForQuestionAnswering, AutoTokenizer

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(READER)
        self._model = AutoModelForQuestionAnswering.from_pretrained(READER).eval()
        self._lock = threading.Lock()

    def read(self, question: str, texts: list[str]) -> list[Span]:
        with self._lock:
            batch = self._tokenizer(
                [question] * len(texts),
                texts,
                truncation="only_second",
                max_length=MAX_TOKENS,
                padding=True,
                return_offsets_mapping=True,
                return_tensors="pt",
            )
            offsets = batch.pop("offset_mapping").numpy()
            with self._torch.inference_mode():
                output = self._model(**batch)
        starts, ends = output.start_logits.numpy(), output.end_logits.numpy()
        return [
            best_span(starts[i], ends[i], offsets[i], batch.sequence_ids(i))
            for i in range(len(texts))
        ]


def best_span(starts, ends, offsets, sequence_ids) -> Span:
    """The best start and end inside the passage, with the end after the start and close to it."""
    inside = np.array([s == 1 for s in sequence_ids])
    scores = np.where(inside, starts, -np.inf)[:, None] + np.where(inside, ends, -np.inf)[None, :]
    every = np.ones_like(scores, dtype=bool)
    scores = np.where(np.triu(every) & ~np.triu(every, MAX_ANSWER_TOKENS), scores, -np.inf)
    first, last = np.unravel_index(np.argmax(scores), scores.shape)
    no_answer = starts[0] + ends[0]
    return Span(
        int(offsets[first][0]), int(offsets[last][1]), float(scores[first, last] - no_answer)
    )


@dataclass(frozen=True)
class Models:
    embedder: Embedder
    reranker: Reranker
    reader: Reader
    is_order: Callable[[list[str]], list[bool]]  # one answer for each text

    @property
    def names(self) -> dict[str, str]:
        return {"embedder": self.embedder.name, "reranker": RERANKER, "reader": READER}

    @classmethod
    def load(cls) -> "Models":
        from .orders import OrderCheck

        embedder = Embedder()
        return cls(embedder, Reranker(), Reader(), OrderCheck(embedder))
