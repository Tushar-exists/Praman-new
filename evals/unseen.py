"""Is another search model better on questions that nobody has seen? Meant to be run once.

    uv run python -m evals.unseen learn    # confidence weights for the new model, about 15 minutes
    uv run python -m evals.unseen today    # each about 30 minutes on a laptop
    uv run python -m evals.unseen new
    uv run python -m evals.unseen compare

The questions come from MLQA, in 7 languages. Half of them are in another language than their
document. Articles that are in SQuAD are left out, because the reader learned from those. For 120
questions the text with the answer is not among the documents. The rule was fixed before the run:
the new model wins only with more right answers than luck explains (sign test, p < 0.05) and no
larger share of wrong ones."""

import io
import json
import random
import sys
import tempfile
import zipfile
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import httpx

from praman import confidence, evals, models
from praman.config import Config
from praman.engine import Engine
from praman.settings import Settings
from praman.store import Store

from . import train_confidence
from .check import chance
from .development import SQUAD, _download

MLQA = "https://dl.fbaipublicfiles.com/MLQA/MLQA_V1.zip"
LANGUAGES = ["ar", "de", "en", "es", "hi", "vi", "zh"]
NEW = ("intfloat/multilingual-e5-base", "d128750597153bb5987e10b1c3493a34e5a4502a")
SAVED = Path("data/unseen")
ANSWERED, WITHOUT = 300, 120


def questions() -> tuple[list[dict], dict[str, str]]:
    """The questions, and the documents they are asked about."""
    kept = SAVED / "questions.json"
    if kept.exists():
        return tuple(json.loads(kept.read_text("utf-8")))
    raw = httpx.get(MLQA, timeout=600).raise_for_status().content
    known = {
        article["title"].replace("_", " ").casefold()
        for address in (SQUAD, SQUAD.replace("dev", "train"))
        for article in _download(address)
    }
    with zipfile.ZipFile(io.BytesIO(raw)) as folder:

        def load(document: str, question: str) -> list[dict]:
            name = f"MLQA_V1/test/test-context-{document}-question-{question}.json"
            return json.loads(folder.read(name))["data"]

        title_of = {
            q["id"]: a["title"].replace("_", " ").casefold()
            for a in load("en", "en")
            for p in a["paragraphs"]
            for q in p["qas"]
        }
        luck, asked, documents, used = random.Random(23), [], {}, set()
        pools = {}
        for number in range(ANSWERED + WITHOUT):
            document = LANGUAGES[number % len(LANGUAGES)]
            others = [language for language in LANGUAGES if language != document]
            question = document if number // len(LANGUAGES) % 2 else luck.choice(others)
            if (document, question) not in pools:
                pools[document, question] = [
                    (title_of[q["id"]], p["context"], q)
                    for a in load(document, question)
                    for p in a["paragraphs"]
                    for q in p["qas"]
                    if title_of.get(q["id"], "") not in known | {""}
                ]
                luck.shuffle(pools[document, question])
            pool = pools[document, question]
            title, context, q = pool.pop()
            while title in used:  # one question for each article, so that none counts twice
                title, context, q = pool.pop()
            used.add(title)
            has = number < ANSWERED
            if has:
                documents[f"{number}.md"] = context
            asked.append(
                {
                    "question": q["question"],
                    "answer": q["answers"][0]["text"] if has else None,
                    "kind": "same language" if document == question else "other language",
                    "document": f"{number}.md" if has else None,
                }
            )
    luck.shuffle(asked)
    SAVED.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps([asked, documents], ensure_ascii=False), "utf-8")
    return asked, documents


def use_new_model() -> None:
    name, commit = NEW
    models.REVISIONS[name] = commit
    models.EMBEDDER = models.Embedder.name = name


def load() -> models.Models:
    """Without the check for hidden orders: it is trained on the vectors of today's model."""
    embedder = models.Embedder()
    return models.Models(
        embedder, models.Reranker(), models.Reader(), lambda texts: [False] * len(texts)
    )


def learn() -> None:
    use_new_model()
    models.Models.load = staticmethod(load)
    rows = SAVED / "development.json"
    train_confidence.ask_all({"reranked": Settings()}, rows, ("choose",))
    weights = train_confidence.learn([r for r in json.loads(rows.read_text("utf-8")) if r["signs"]])
    (SAVED / "weights.json").write_text(json.dumps(weights))
    print("base, reader, lead, rerank =", weights, "before:", confidence.RERANKED)


def run(name: str) -> None:
    asked, documents = questions()
    if name == "new":
        use_new_model()
        confidence.RERANKED = tuple(json.loads((SAVED / "weights.json").read_text()))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder), files=1000, passages=10_000)
        engine = Engine(config, Store(config), load())
        key_id = engine.store.keys.create("MLQA")[0]
        for title, text in documents.items():
            engine.add_document(key_id, title, text.encode())
        library, attempts = engine.library(key_id), []
        print(len(library.texts), "passages", flush=True)
        for number, one in enumerate(asked):
            row = {"id": number, "question": one["question"], "answer": one["answer"]}
            attempts.append(asdict(evals.try_question(row, library, Settings(), engine.models)))
            if number % 40 == 39:
                print(number + 1, flush=True)
    (SAVED / f"{name}.json").write_text(json.dumps(attempts, ensure_ascii=False), "utf-8")


def compare() -> None:
    asked, _ = questions()
    today, new = (json.loads((SAVED / f"{n}.json").read_text("utf-8")) for n in ("today", "new"))
    for name, attempts in (("today", today), ("new", new)):
        for kind in ("same language", "other language"):
            some = [a["outcome"] for a, q in zip(attempts, asked, strict=True) if q["kind"] == kind]
            print(name, kind, dict(Counter(some)))
        count = Counter(a["outcome"] for a in attempts)
        share = count["wrong"] / max(1, count["wrong"] + count["right"])
        seconds = sum(a["ms"] for a in attempts) / len(attempts) / 1000
        print(f"{name}: {dict(count)}, {share:.1%} of answers wrong, {seconds:.1f} s a question")
    pairs = [
        (a["outcome"] == "right", b["outcome"] == "right") for a, b in zip(today, new, strict=True)
    ]
    better, worse = pairs.count((False, True)), pairs.count((True, False))
    print(f"right only with the new model: {better}, only with today's: {worse}")
    print(f"by luck alone: p = {chance(better, worse):.3f}")


if __name__ == "__main__":
    steps = {"learn": learn, "compare": compare}
    chosen = sys.argv[1]
    steps[chosen]() if chosen in steps else run(chosen)
