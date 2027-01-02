"""The final exam: the whole product, as a new key gets it, on the questions that are reported.

    python -m evals.exam fresh 1 3       # part 1 of 3, of one set: fresh, mlqa or squad
    python -m evals.exam report OLD NEW  # compares the saved answers of two versions

Nothing may be chosen with these questions. So a change is developed on evals/signals.py first, and
this runs once for each version, by the Exam workflow. There it also tries the last release on the
same questions, with the `praman` folder of that release. The sample is the fourth set: see
evals/record_sample.py.

The rule, written down before the first run: a version is released when it gives fewer wrong answers
over the three sets together, and does not lose more than two right ones for each wrong one less."""

import json
import random
import sys
import tempfile
from collections import Counter
from pathlib import Path

from praman import pipeline
from praman.config import Config
from praman.engine import Engine
from praman.models import Models
from praman.settings import Settings
from praman.store import Store

from . import unseen
from .check import chance
from .development import halves, not_learned_from
from .train_confidence import is_right

SAVED = Path("data/exam")
OUTCOMES = ("right", "refused", "not answered", "wrong")


def fresh() -> tuple[list[dict[str, str]], list[tuple]]:
    libraries, questions = halves()["check"]
    return libraries, [(q.library, q.kind, q.question, list(q.answers)) for q in questions]


def mlqa() -> tuple[list[dict[str, str]], list[tuple]]:
    asked, documents = unseen.questions()
    return [documents], [
        (0, q["kind"], q["question"], [q["answer"]] if q["answer"] else []) for q in asked
    ]


def squad() -> tuple[list[dict[str, str]], list[tuple]]:
    """The same 6 articles and 300 questions as evals/limit.py."""
    chosen = random.Random(11).sample(not_learned_from(), 6)
    paragraphs = [paragraph for article in chosen for paragraph in article["paragraphs"]]
    asked = [
        (0, "english", q["question"], [q["answers"][0]["text"]] if q["answers"] else [])
        for paragraph in paragraphs
        for q in paragraph["qas"]
    ]
    random.Random(11).shuffle(asked)
    documents = {
        f"{article['title']}.md": "\n\n".join(p["context"] for p in article["paragraphs"])
        for article in chosen
    }
    return [documents], asked[:300]


def run(name: str, part: int, parts: int) -> None:
    libraries, asked = {"fresh": fresh, "mlqa": mlqa, "squad": squad}[name]()
    rows, models = [], Models.load()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder), files=1000, passages=10_000)
        engine, opened = Engine(config, Store(config), models), []
        for documents in libraries:
            key_id = engine.store.keys.create(name)[0]
            for title, text in documents.items():
                engine.add_document(key_id, title, text.encode())
            opened.append(engine.library(key_id))
        for number, (library, kind, question, answers) in list(enumerate(asked))[part - 1 :: parts]:
            result = pipeline.ask(question, opened[library], Settings(), models)
            if result.answer is None:
                outcome = "not answered" if answers else "refused"
            else:
                outcome = "right" if is_right(result.answer, answers) else "wrong"
            rows.append(
                {
                    **{"number": number, "kind": kind, "question": question, "answers": answers},
                    **{"outcome": outcome, "best": result.best, "confidence": result.confidence},
                    "ms": sum(result.timings_ms.values()),
                }
            )
    SAVED.mkdir(parents=True, exist_ok=True)
    (SAVED / f"{name}-{part}.json").write_text(json.dumps(rows, ensure_ascii=False), "utf-8")


def load(folder: str, name: str) -> dict[int, dict]:
    files = Path(folder).glob(f"{name}-*.json")
    return {row["number"]: row for f in files for row in json.loads(f.read_text("utf-8"))}


def report(old: str, new: str) -> None:
    every: list[tuple[str, str]] = []
    for name in ("fresh", "mlqa", "squad"):
        before, now = load(old, name), load(new, name)
        assert before.keys() == now.keys()
        print(f"\n{name}: {len(now)} questions")
        for label, rows in (("before", before), ("now", now)):
            _line(label, list(rows.values()))
        for kind in sorted({row["kind"] for row in now.values()}):
            for label, rows in (("before", before), ("now", now)):
                _line(f"  {kind}, {label}", [row for row in rows.values() if row["kind"] == kind])
        pairs = [(before[n]["outcome"], now[n]["outcome"]) for n in now]
        _changes(pairs)
        every += pairs
    print("\nAll three together")
    _changes(every)
    _quieter(old, new)


def _quieter(old: str, new: str) -> None:
    """Is the new version better, or only more often silent? The old one gets a higher bar, until it
    gives as many right answers as the new one. This describes. It is no way to choose a bar."""
    for names in (("fresh", "mlqa", "squad"), ("fresh",), ("mlqa",), ("squad",)):
        before, now = (
            [row for name in names for row in load(folder, name).values()] for folder in (old, new)
        )
        right, wrong = (sum(row["outcome"] == one for row in now) for one in ("right", "wrong"))
        given = [row for row in before if row["outcome"] in ("right", "wrong")]
        given.sort(key=lambda row: -row["confidence"])
        kept = Counter()
        for row in given:
            kept[row["outcome"]] += 1
            if kept["right"] == right:
                break
        print(
            f"  {', '.join(names)}: now {right} right, {wrong} wrong. Before, with a higher bar: "
            f"{kept['right']} right, {kept['wrong']} wrong"
        )


def _line(label: str, rows: list[dict]) -> None:
    count = Counter(row["outcome"] for row in rows)
    share = count["wrong"] / max(1, count["right"] + count["wrong"])
    seconds = sum(row["ms"] for row in rows) / len(rows) / 1000
    ends = ", ".join(f"{count[name]} {name}" for name in OUTCOMES)
    print(f"  {label:50} {ends} | {share:.1%} of answers wrong | {seconds:.1f} s")


def _changes(pairs: list[tuple[str, str]]) -> None:
    for name in ("right", "wrong"):
        gained = sum(a != name and b == name for a, b in pairs)
        lost = sum(a == name and b != name for a, b in pairs)
        luck = min(1.0, 2 * chance(max(gained, lost), min(gained, lost)))  # in both directions
        print(f"  {name}: {gained} new, {lost} gone. By luck alone: p = {luck:.3f}")


if __name__ == "__main__":
    what, *more = sys.argv[1:]
    if what == "report":
        report(*more)
    else:
        run(what, *map(int, more or ("1", "1")))
