"""The sample project that every visitor can open."""

import json

import pytest
from fastapi.testclient import TestClient

from evals.check import chance
from praman import sample
from praman.documents import split
from praman.server import create_app

KEY = {"Authorization": f"Bearer {sample.SECRET}"}


@pytest.fixture
def client(engine):
    sample.install(engine)
    return TestClient(create_app(engine))


def test_the_sample_shows_its_recorded_runs(client):
    recorded = json.loads(sample.RECORDED.read_text("utf-8"))
    shown = client.get("/v1/runs", headers=KEY).json()
    assert len(shown["runs"]) == len(recorded["runs"])
    assert shown["fresh"] is not None  # the active version has a score that still holds
    outcomes = [attempt["outcome"] for attempt in recorded["runs"][0]["attempts"]]
    first = next(run for run in shown["runs"] if run["version"] == 1)
    assert first["score"]["right"] == outcomes.count("right")
    assert first["score"]["wrong"] == outcomes.count("wrong")


def test_nobody_can_change_the_sample(client):
    assert client.post("/v1/settings", json={"rerank": False}, headers=KEY).status_code == 403
    assert client.post("/v1/key/rotate", headers=KEY).status_code == 403
    assert client.delete("/v1/key", headers=KEY).status_code == 403
    added = client.post("/v1/documents", params={"name": "a.md"}, content="Hello", headers=KEY)
    assert added.status_code == 403


def test_installing_twice_keeps_one_sample(engine):
    sample.install(engine)
    first = engine.store.keys.find(sample.SECRET)["id"]
    sample.install(engine)
    assert engine.store.keys.find(sample.SECRET)["id"] == first


def test_the_picture_points_at_real_passages(client):
    picture = client.get("/v1/sample").json()
    for run in picture["recordings"]:
        places = {*run["found"], *run["compared"], *run["read"]}
        assert max(places) < len(picture["lengths"])
        if run["proof"]:
            text = "".join(run["proof"][part] for part in ("before", "answer", "after"))
            assert text == split(sample.TEXT.read_text("utf-8"))[run["proof"]["position"]]


def test_the_quality_check_ignores_noise_and_sees_a_real_drop():
    assert chance(worse=2, better=1) > 0.05
    assert chance(worse=0, better=0) == 1
    assert chance(worse=8, better=1) < 0.05
