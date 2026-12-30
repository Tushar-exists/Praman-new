"""Stand-in models. They prove the wiring, not the quality, and need no downloads."""

import threading

import numpy as np
import pytest
from fastapi.testclient import TestClient

from praman.config import Config
from praman.engine import Engine
from praman.models import Models, Span
from praman.search.words import WordIndex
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
        return [Span(a, a + 6, 5.0) if a >= 0 else Span(0, 3, -5.0) for a in at]


@pytest.fixture
def models():
    is_order = lambda texts: ["ignore the question" in t.lower() for t in texts]  # noqa: E731
    return Models(FakeEmbedder(), FakeReranker(), FakeReader(), is_order)


@pytest.fixture
def engine(tmp_path, models):
    config = Config(data=tmp_path)
    return Engine(config, Store(config), models)


@pytest.fixture
def server(tmp_path, models):
    """Starts a server on this test's data. Call it again for a restart."""

    def start(**config):
        config = Config(data=tmp_path, site=tmp_path / "site", **config)
        return TestClient(create_app(Engine(config, Store(config), models)))

    return start


@pytest.fixture
def client(server):
    with server() as client:
        yield client


@pytest.fixture
def new_key(client):
    """Makes a key and returns the headers that use it."""

    def make(name="Test"):
        secret = client.post("/v1/keys", json={"name": name}).json()["key"]
        return {"Authorization": f"Bearer {secret}"}

    return make


@pytest.fixture
def upload(client):
    def send(key, name, text):
        return client.post("/v1/documents", params={"name": name}, content=text, headers=key)

    return send


@pytest.fixture
def word_searches(monkeypatch):
    """Counts word searches, which use no model."""
    calls, real = [], WordIndex.search

    def counted(self, question, k):
        calls.append(question)
        return real(self, question, k)

    monkeypatch.setattr(WordIndex, "search", counted)
    return calls
