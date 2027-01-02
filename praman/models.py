"""The models. All are multilingual and run on a CPU.

OpenVINO runs them. It gives the same numbers as the original PyTorch models, in about half the
time. The first start converts each one, which takes about half a minute."""

import logging
import os
import tempfile
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .confidence import NOBODY
from .problem import Problem

# Without this, converting a model reports to Google Analytics. Read by OpenVINO when it loads.
os.environ["OPENVINO_TELEMETRY_OPTOUT"] = "1"

log = logging.getLogger("praman")

EMBEDDER = "intfloat/multilingual-e5-small"
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
READER = "deepset/xlm-roberta-large-squad2"
# The exact commit of each model, so a change in someone else's repo can't change the answers here.
REVISIONS = {
    EMBEDDER: "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    RERANKER: "1427fd652930e4ba29e8149678df786c240d8825",
    READER: "dafe59921a75cdffc06ed3ad6e45c581b22b85cc",
}
MAX_TOKENS = 512  # the most these models can read at once
MAX_ANSWER_TOKENS = 30
TOGETHER = 10  # texts in one batch
ROUND = 32  # tokens. OpenVINO keeps some memory for every length it meets, so there are only a few


class Network:
    """One model and its tokenizer."""

    def __init__(self, name: str, kind: str):
        import openvino
        from transformers import AutoTokenizer

        path = _place(name)
        # Once a model is here, a start asks nobody for anything. The tokenizer comes first, so it
        # is here too when the converted model is.
        self._tokenizer = AutoTokenizer.from_pretrained(
            name, revision=REVISIONS[name], local_files_only=path.exists()
        )
        if not path.exists():
            _prepare(name, kind, path)
        self._network = openvino.compile_model(path, "CPU")
        self._lock = threading.Lock()  # a tokenizer can't be used by two requests at once

    def run(self, texts: list[str], question: str | None = None) -> Iterator[tuple]:
        """Gives (position in `texts`, the encoded text, its row of every output). Texts of a like
        length go together, because a short text next to a long one is filled up with nothing."""
        if question is not None:
            with self._lock:
                size = len(self._tokenizer(question)["input_ids"])
            if size > MAX_TOKENS - 8:  # no room for a passage, and the tokenizer would fail
                raise Problem(422, "This question is too long. Ask it in fewer words.")
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        for at in range(0, len(order), TOGETHER):
            batch = order[at : at + TOGETHER]
            some = [texts[i] for i in batch]
            with self._lock:
                encoded = self._tokenizer(
                    *([some] if question is None else [[question] * len(some), some]),
                    truncation=True if question is None else "only_second",
                    max_length=MAX_TOKENS,
                    padding=True,
                    pad_to_multiple_of=ROUND,
                    return_offsets_mapping=True,
                    return_tensors="np",
                )
                words = [encoded["input_ids"].astype("int64")]
                words.append(encoded["attention_mask"].astype("int64"))
                found = self._network(words)
                outputs = [np.array(found[i]) for i in range(len(found))]
            for row, position in enumerate(batch):
                yield position, encoded[row], [output[row] for output in outputs]


def _place(name: str) -> Path:
    """Where the model in the format of OpenVINO is kept, next to the downloaded one."""
    import openvino
    from huggingface_hub.constants import HF_HUB_CACHE

    folder = Path(HF_HUB_CACHE) / "praman" / openvino.__version__.split("-")[0]
    return folder / f"{name.replace('/', '--')}-{REVISIONS[name][:8]}.xml"


def _prepare(name: str, kind: str, path: Path) -> None:
    import openvino

    log.info("First start: downloading and preparing %s. This can take minutes.", name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as unfinished:
        made = Path(unfinished) / path.name
        openvino.save_model(_convert(name, kind), made)
        # The .xml comes last, so a start that was stopped halfway never leaves half a model.
        os.replace(made.with_suffix(".bin"), path.with_suffix(".bin"))
        os.replace(made, path)


def _convert(name: str, kind: str):
    import openvino
    import torch
    import transformers

    network = getattr(transformers, kind)
    model = network.from_pretrained(name, revision=REVISIONS[name], dtype=torch.float32).eval()

    class Plain(torch.nn.Module):
        """The same model, with a plain list of outputs."""

        def __init__(self):
            super().__init__()
            self.model = model

        def forward(self, words, mask):
            found = self.model(input_ids=words, attention_mask=mask)
            if kind == "AutoModel":
                return found.last_hidden_state
            return found.logits if "logits" in found else (found.start_logits, found.end_logits)

    # Real words and a filled-up end. With a mask of only ones, the model leaves the mask out.
    words = torch.tensor([[0, 87, 23, 45, 2], [0, 87, 2, 1, 1]])
    mask = torch.tensor([[1, 1, 1, 1, 1], [1, 1, 1, 0, 0]])
    size = {0: torch.export.Dim("texts", max=512), 1: torch.export.Dim("tokens", max=MAX_TOKENS)}
    with torch.inference_mode():
        program = torch.export.export(
            *(Plain(), (words, mask)), dynamic_shapes=(size, size), strict=False
        )
    return openvino.convert_model(program)


class Embedder:
    """Text to vectors. The model was trained with these two prefixes, and needs them."""

    name = EMBEDDER

    def __init__(self):
        self._network = Network(EMBEDDER, "AutoModel")

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {t}" for t in texts])

    def question(self, text: str) -> np.ndarray:
        return self._encode([f"query: {text}"])[0]

    def _encode(self, texts: list[str]) -> np.ndarray:
        """The mean over all tokens of a text, brought to length 1."""
        vectors = [None] * len(texts)
        for position, encoded, (tokens,) in self._network.run(texts):
            vector = tokens[np.array(encoded.attention_mask) == 1].mean(axis=0)
            length = np.linalg.norm(vector)
            if not (np.isfinite(length) and length > 0):  # saved, it would never be found again
                raise ValueError("The search model gave a vector that can't be used.")
            vectors[position] = vector / length
        return np.array(vectors, dtype="float32")


class Reranker:
    def __init__(self):
        self._network = Network(RERANKER, "AutoModelForSequenceClassification")

    def scores(self, question: str, texts: list[str]) -> list[float]:
        scores = [0.0] * len(texts)
        for position, _, (score,) in self._network.run(texts, question):
            scores[position] = float(score[0])
        return scores


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    score: float  # how much likelier these words are than "no answer here"
    rival: float = NOBODY  # the same for the best words fully before or after these


class Reader:
    """Marks the exact words that answer a question. It can only quote, so it can't invent."""

    def __init__(self):
        self._network = Network(READER, "AutoModelForQuestionAnswering")

    def read(self, question: str, texts: list[str]) -> list[Span]:
        spans = [Span(0, 0, 0.0)] * len(texts)
        for position, encoded, (starts, ends) in self._network.run(texts, question):
            spans[position] = best_span(starts, ends, encoded.offsets, encoded.sequence_ids)
        return spans


def best_span(starts, ends, offsets, sequence_ids) -> Span:
    """The best start and end inside the passage, with the end after the start and close to it.
    Without one good number there is no answer: a place without words, and the lowest score."""
    no_answer = starts[0] + ends[0]
    inside = np.array([s == 1 for s in sequence_ids])
    starts = np.where(inside & np.isfinite(starts), starts, -np.inf)
    ends = np.where(inside & np.isfinite(ends), ends, -np.inf)
    scores = starts[:, None] + ends[None, :]
    every = np.ones_like(scores, dtype=bool)
    allowed = np.triu(every) & ~np.triu(every, MAX_ANSWER_TOKENS) & np.isfinite(scores)
    if not allowed.any() or not np.isfinite(no_answer):
        return Span(0, 0, NOBODY)
    scores = np.where(allowed, scores, -np.inf)
    first, last = np.unravel_index(np.argmax(scores), scores.shape)
    others = scores[:first, :first], scores[last + 1 :, last + 1 :]
    rival = max([NOBODY, *(float(part.max() - no_answer) for part in others if part.size)])
    return Span(
        int(offsets[first][0]), int(offsets[last][1]), float(scores[first, last] - no_answer), rival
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
