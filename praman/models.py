from dataclasses import dataclass

import numpy as np

EMBEDDER = "intfloat/multilingual-e5-small"
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
READER = "deepset/xlm-roberta-large-squad2"
MAX_ANSWER_TOKENS = 30


class Embedder:
    def __init__(self, name: str = EMBEDDER, device: str = "cpu"):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(name, device=device)

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {t}" for t in texts])

    def question(self, text: str) -> np.ndarray:
        return self._encode([f"query: {text}"])[0]

    def _encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, batch_size=64, normalize_embeddings=True)


class Reranker:
    def __init__(self, name: str = RERANKER, device: str = "cpu"):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(name, max_length=384, device=device)

    def scores(self, question: str, texts: list[str]) -> list[float]:
        return [float(s) for s in self.model.predict([(question, t) for t in texts])]


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    confidence: float  # how much more likely this span is than "no answer here"


class Reader:
    """Finds the exact words that answer a question, so every answer is a quote."""

    def __init__(self, name: str = READER, device: str = "cpu"):
        import torch
        from transformers import AutoModelForQuestionAnswering, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForQuestionAnswering.from_pretrained(name).eval().to(device)

    def read(self, question: str, texts: list[str]) -> list[Span]:
        batch = self.tokenizer(
            [question] * len(texts),
            texts,
            truncation="only_second",
            max_length=384,
            padding=True,
            return_offsets_mapping=True,
            return_tensors="pt",
        )
        offsets = batch.pop("offset_mapping").numpy()
        with self.torch.inference_mode():
            output = self.model(**batch.to(self.model.device))
        starts, ends = output.start_logits.cpu().numpy(), output.end_logits.cpu().numpy()
        return [
            best_span(starts[i], ends[i], offsets[i], batch.sequence_ids(i))
            for i in range(len(texts))
        ]


def best_span(starts, ends, offsets, sequence_ids) -> Span:
    inside = np.array([s == 1 for s in sequence_ids])
    scores = np.where(inside, starts, -np.inf)[:, None] + np.where(inside, ends, -np.inf)[None, :]
    allowed = np.triu(np.ones_like(scores, dtype=bool)) & ~np.triu(
        np.ones_like(scores, dtype=bool), MAX_ANSWER_TOKENS
    )
    scores = np.where(allowed, scores, -np.inf)
    first, last = np.unravel_index(np.argmax(scores), scores.shape)
    no_answer = starts[0] + ends[0]
    return Span(
        int(offsets[first][0]), int(offsets[last][1]), float(scores[first, last] - no_answer)
    )
