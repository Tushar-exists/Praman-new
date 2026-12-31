"""What the tests share: a server on stand-in models, and short ways to use it."""

import pytest
from fastapi.testclient import TestClient

from praman.config import Config
from praman.engine import Engine
from praman.search.words import WordIndex
from praman.server import create_app
from praman.store import Store

from .stand_in import stand_ins


@pytest.fixture
def models():
    return stand_ins()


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
