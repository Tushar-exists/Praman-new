"""Stand-in models. They prove the wiring, not the quality, and need no downloads.

uv run python -m tests.stand_in   # a whole server with them, for the browser tests"""

import tempfile
import threading
from pathlib import Path

import numpy as np

from praman import sample
from praman.config import Config
from praman.engine import Engine
from praman.models import Models, Span
from praman.server import create_app
from praman.store import Store

TOPICS = (("tokyo", "東京"), ("leave", "congé"), ("coffee", "café"))


def topics(text: str) -> np.ndarray:
    found = np.array([any(w in text.lower() for w in t) for t in TOPICS], dtype="float32")
    return found / max(1, np.linalg.norm(found))


class FakeEmbedder:
    name = "fake"

    def __init__(self):
        self.questions = 0

    def passages(self, texts):
        return np.stack([topics(t) for t in texts])

    def question(self, text):
        self.questions += 1
        return topics(text)


class FakeReranker:
    def __init__(self):
        self.batches = []

    def scores(self, question, texts):
        self.batches.append(len(texts))
        return [float(topics(question) @ topics(t)) for t in texts]


class FakeReader:
    """Knows one answer: Tokyo Tower was finished in 1958."""

    def __init__(self):
        self.calls = 0
        self._open = threading.Event()
        self._open.set()

    def block(self):
        """Makes every read wait, until the returned function is called."""
        self._open.clear()
        return self._open.set

    def read(self, question, texts):
        self._open.wait(5)
        self.calls += 1
        at = [t.find(" 1958") if topics(question)[0] else -1 for t in texts]
        return [Span(a, a + 6, 9.0) if a >= 0 else Span(0, 3, -9.0) for a in at]


def is_order(texts):
    return ["ignore the question" in text.lower() for text in texts]


def stand_ins() -> Models:
    return Models(FakeEmbedder(), FakeReranker(), FakeReader(), is_order)  # pyright: ignore


if __name__ == "__main__":
    import uvicorn

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), stand_ins())
        sample.install(engine)
        uvicorn.run(create_app(engine), port=8099, log_level="warning")
