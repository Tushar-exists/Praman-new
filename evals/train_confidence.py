"""Finds the weights of praman/confidence.py, and measures them.

    uv run python -m evals.train_confidence ask   # about 45 minutes on a laptop
    uv run python -m evals.train_confidence fit   # a second

`ask` tries the development questions and saves the signs of every answer it had in mind. `fit`
learns the weights on the half to choose with, and prints what they do on the other half."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from praman import confidence, pipeline
from praman.config import Config
from praman.engine import Engine
from praman.models import Models
from praman.search.words import same
from praman.settings import Settings
from praman.store import Store

from .development import halves

SAVED = Path("data/confidence.json")
PENALTY = 1.0  # keeps the weights small
SETTINGS = {
    "reranked": Settings(),
    "not reranked": Settings(rerank=False, second_look=False),
}


def ask_all(settings: dict[str, Settings], saved: Path, only: tuple = ("choose", "check")) -> None:
    rows, models = [], Models.load()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), models)
        for half, (libraries, questions) in halves().items():
            if half not in only:
                continue
            opened = []
            for documents in libraries:
                key_id = engine.store.keys.create(half)[0]
                for name, text in documents.items():
                    engine.add_document(key_id, name, text.encode())
                opened.append(engine.library(key_id))
            for number, asked in enumerate(questions, 1):
                for name, chosen in settings.items():
                    if name == "not reranked" and number % 2:
                        continue  # half as many: these take as long, and have one weight less
                    result = pipeline.ask(asked.question, opened[asked.library], chosen, models)
                    rows.append(
                        {
                            **{"half": half, "settings": name, "kind": asked.kind},
                            **{"question": asked.question, "answers": asked.answers},
                            **{"signs": result.signs, "best": result.best},
                            "score": result.confidence,
                            "ms": sum(result.timings_ms.values()),
                            "steps": result.timings_ms,
                        }
                    )
                if number % 20 == 0:
                    print(half, number, flush=True)
                    saved.parent.mkdir(exist_ok=True)
                    saved.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
    saved.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")


def is_right(answer: str | None, answers: list[str]) -> bool:
    return bool(answer) and any(same(answer, expected) for expected in answers)


def learn(rows: list[dict]) -> list[float]:
    """Logistic regression by Newton's method. Returns the base, then a weight for each sign."""
    signs = [(answer, *numbers) for row in rows for answer, *numbers in row["signs"]]
    known = [is_right(answer, row["answers"]) for row in rows for answer, *_ in row["signs"]]
    x = np.array([[1.0, *(number or 0.0 for number in numbers)] for _, *numbers in signs])
    y = np.array(known, dtype=float)
    size = x.std(axis=0)
    size[size == 0] = 1  # the base, and a rerank score that is never there
    x = x / size
    weights, small = np.zeros(len(size)), np.diag([1e-6, *[PENALTY] * (len(size) - 1)])
    for _ in range(30):
        p = 1 / (1 + np.exp(-x @ weights))
        bend = x.T @ (x * (p * (1 - p))[:, None]) + small
        weights -= np.linalg.solve(bend, x.T @ (p - y) + small @ weights)
    return [round(float(w), 3) for w in weights / size]


def best_answers(rows: list[dict], weights: list[float]) -> list[tuple[float, bool, dict]]:
    """For each question: the chance of its likeliest answer, and whether it is right."""
    found = []
    for row in rows:
        chances = [
            confidence.chance(*numbers, weights=weights) if answer else 0.0
            for answer, *numbers in row["signs"]
        ]
        best = int(np.argmax(chances))
        found.append((chances[best], is_right(row["signs"][best][0], row["answers"]), row))
    return found


def outcomes(found, answer_above: float) -> Counter:
    def outcome(chance, right, row):
        if chance >= answer_above:
            return "right" if right else "wrong"
        return "not answered" if row["answers"] else "refused"

    return Counter(outcome(*one) for one in found)


def share_wrong(count: Counter) -> float:
    return count["wrong"] / max(1, count["right"] + count["wrong"])


def tried_on_unseen(rows: list[dict]) -> list[tuple[float, bool, dict]]:
    """Each fifth is judged by weights that were learned on the other four."""
    found = []
    for part in range(5):
        weights = learn([row for i, row in enumerate(rows) if i % 5 != part])
        found += best_answers(rows[part::5], weights)
    return found


def fit() -> None:
    rows = json.loads(SAVED.read_text("utf-8"))
    for name in SETTINGS:
        choose, check = (
            [r for r in rows if r["settings"] == name and r["half"] == half and r["signs"]]
            for half in ("choose", "check")
        )
        weights = learn(choose)
        print(f"\n{name}: base, reader, lead, rerank, and place if it was used = {weights}")
        print("answer above | to choose with (unseen fifths) | to check with")
        unseen, checked = tried_on_unseen(choose), best_answers(check, weights)
        for step in range(8, 19):
            line = [outcomes(found, step / 20) for found in (unseen, checked)]
            print(f"{step / 20:.2f}", *(f"{dict(c)} {share_wrong(c):.0%} wrong" for c in line))
        print("Is a chance of 80% right 80% of the time? On the half to check with:")
        for low in (0, 0.2, 0.4, 0.6, 0.8):
            near = [
                right for chance, right, _ in checked if low <= chance < low + 0.2 + (low == 0.8)
            ]
            print(f"  {low:.0%} to {low + 0.2:.0%}: {sum(near)} of {len(near)} right")
        above = Settings().answer_above
        for kind in sorted({row["kind"] for row in check}):
            print(
                f"  {kind}: {dict(outcomes([f for f in checked if f[2]['kind'] == kind], above))}"
            )
        seconds = [row["ms"] / 1000 for row in check]
        print(f"  seconds: {np.median(seconds):.1f} median, {np.mean(seconds):.1f} mean")


if __name__ == "__main__":
    fit() if sys.argv[1:] == ["fit"] else ask_all(SETTINGS, SAVED)
