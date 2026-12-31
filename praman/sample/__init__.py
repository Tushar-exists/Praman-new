"""The sample project that every visitor can open: NASA's press kit for Apollo 11, from 1969.

Its answers are live. Its test runs and its graph were recorded with the real models by
evals/record_sample.py, so that a new server doesn't need half an hour to show them."""

import hashlib
import json
from pathlib import Path

from ..documents import split
from ..evals import Attempt
from ..settings import Settings

SECRET = "pk_sample"  # noqa: S105 - known to everyone: this key can read and ask, and change nothing
FOLDER = Path(__file__).parent
TEXT, QUESTIONS = FOLDER / "apollo-11.md", FOLDER / "questions.json"
RECORDED = FOLDER / "recorded.json"
NAME = "Apollo 11 press kit.md"


def install(engine) -> None:
    """Adds the sample, or replaces one from an older release."""
    store, mark = engine.store, engine.config.data / "sample.txt"
    release = hashlib.sha256(TEXT.read_bytes() + RECORDED.read_bytes()).hexdigest()
    old = store.keys.find(SECRET)
    if old and mark.exists() and mark.read_text() == release:
        return
    if old:
        store.keys.delete(old["id"])
    key_id = create(engine)
    recorded = json.loads(RECORDED.read_text("utf-8"))
    ids = {q["question"]: q["id"] for q in store.tests.questions(key_id)}
    state = store.documents.state(key_id)
    for run in reversed(recorded["runs"]):  # the settings of a new key come last, as the newest
        version = 1
        if run["settings"] != Settings().model_dump():
            version = store.keys.save_settings(key_id, Settings(**run["settings"]))
        attempts = [Attempt(ids[a["question"]], **a) for a in run["attempts"]]
        store.tests.save_run(key_id, version, state, attempts, run["at"])
    if recorded["links"]:
        passages = [passage["id"] for passage in store.links.unread(key_id)]
        links = [(passages[at], *link) for at, *link in recorded["links"]]
        store.links.save(key_id, passages, links)
        store.documents.forget(key_id)
    store.keys.date_versions(key_id, min(run["at"] for run in recorded["runs"]))
    store.keys.use_version(key_id, 1)
    mark.write_text(release)


def create(engine) -> str:
    """The sample without anything recorded: its document and its test questions."""
    key_id, _ = engine.store.keys.create("Sample: Apollo 11", SECRET, read_only=True)
    engine.add_document(key_id, NAME, TEXT.read_bytes())
    questions = [(q["question"], q["answer"]) for q in test_questions("one", "none")]
    engine.store.tests.add(key_id, questions, "model")
    return key_id


def test_questions(*kinds: str) -> list[dict]:
    return [q for q in json.loads(QUESTIONS.read_text("utf-8")) if q["kind"] in kinds]


def picture() -> dict:
    """What the home page draws: the length of every passage, and the recorded questions."""
    lengths = [len(passage) for passage in split(TEXT.read_text("utf-8"))]
    recorded = json.loads(RECORDED.read_text("utf-8"))
    return {"key": SECRET, "lengths": lengths, "recordings": recorded["picture"]}
