"""How good is the search by itself, and at which step are the missed answers lost?

    uv run python -m evals.recall fresh    # about 10 minutes on a laptop
    uv run python -m evals.recall mlqa     # about 20
    uv run python -m evals.recall report   # a second, for those that were run

`fresh` is the half of the development questions that is kept to check with, `mlqa` the questions of
evals/unseen.py. Only questions with an answer count, and only where the passage that holds it is
known. Each is asked once with the settings of a new key, and the list after every step is kept.
Nothing is chosen with these numbers: they only describe."""

import json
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
from .development import Question, halves, right_passages, right_places
from .train_confidence import is_right

SAVED = Path("data/recall")
TOPS = (3, 5, 20)
LOST = {  # in the order of the steps
    "held back": "its sentence looked like an order to the AI, so it was never searched",
    "never found": "none of the searches had it among its first 100",
    "ranked too low": "found, but too low in the joined list to be compared",
    "sorted too low": "compared, but the reranker left it out of the 3 that are read",
    "read wrongly": "read, but the reader pointed at other words, or at none",
    "not trusted": "the right words were read, but it stayed silent or took others",
}


def fresh() -> tuple[list[dict[str, str]], list[Question], dict[str, list[str]]]:
    return (*halves()["check"], right_places())


def mlqa() -> tuple[list[dict[str, str]], list[Question], dict[str, list[str]]]:
    asked, documents = unseen.questions()
    answered = [one for one in asked if one["answer"]]
    questions = [Question(0, one["kind"], one["question"], (one["answer"],)) for one in answered]
    return [documents], questions, {o["question"]: [documents[o["document"]]] for o in answered}


def joined(lists: dict[str, list[int]]) -> list[int]:
    return lists.get("fuse") or lists.get("meaning") or lists.get("words") or []


def sorted_by(step: str, lists: dict[str, list[int]]) -> list[int]:
    """What the reranker compared comes first, and the rest stays as it was."""
    first = lists.get(step) or lists.get("rerank") or []
    return first + [position for position in joined(lists) if position not in first]


SEARCHES = {
    "Word search": lambda lists: lists.get("words", []),
    "Meaning search": lambda lists: lists.get("meaning", []),
    "Both, joined": joined,
    "Both, reranked": lambda lists: sorted_by("rerank", lists),
    "Both, reranked, second look": lambda lists: sorted_by("second_look", lists),
}


def run(name: str) -> None:
    libraries, questions, places = {"fresh": fresh, "mlqa": mlqa}[name]()
    # Each as in the run that the README reports. MLQA was tried without the check for orders.
    models = unseen.load() if name == "mlqa" else Models.load()
    settings, rows = Settings(), []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder), files=1000, passages=10_000)
        engine = Engine(config, Store(config), models)
        opened, held_back = [], []
        for documents in libraries:
            key_id = engine.store.keys.create(name)[0]
            held_back.append([])
            for title, text in documents.items():
                added = engine.add_document(key_id, title, text.encode())
                held_back[-1] += engine.store.documents.orders(key_id, added["id"])
            opened.append(engine.library(key_id))
        asked_about = [asked for asked in questions if asked.answers]
        for number, asked in enumerate(asked_about, 1):
            library = opened[asked.library]
            result = pipeline.ask(asked.question, library, settings, models)
            rows.append(
                {
                    **{"kind": asked.kind, "question": asked.question, "answers": asked.answers},
                    "right_passages": sorted(right_passages(asked, library.texts, places)),
                    "held_back": bool(right_passages(asked, held_back[asked.library], places)),
                    **{"lists": result.lists, "answer": result.answer},
                    "read": [answer for answer, *_ in result.signs],
                    "steps": result.timings_ms,
                }
            )
            if number % 20 == 0 or number == len(asked_about):
                print(name, number, flush=True)
                SAVED.mkdir(parents=True, exist_ok=True)
                saved = json.dumps({"passages": [len(one.texts) for one in opened], "rows": rows})
                (SAVED / f"{name}.json").write_text(saved, "utf-8")


def place(row: dict, ranking: list[int]) -> int | None:
    """Where the first right passage stands, from 1."""
    right = set(row["right_passages"])
    return next((at for at, position in enumerate(ranking, 1) if position in right), None)


def lost_at(row: dict) -> str:
    """The first step after which the answer was gone."""
    if not row["right_passages"]:
        return "held back" if row["held_back"] else "passage unknown"
    lists = row["lists"]
    if any(is_right(answer, row["answers"]) for answer in row["read"]):
        return "not trusted"
    if place(row, lists["final"]):
        return "read wrongly"
    if place(row, lists.get("second_look") or lists.get("rerank") or []):
        return "sorted too low"
    return "ranked too low" if place(row, joined(lists)) else "never found"


def report() -> None:
    for file in sorted(SAVED.glob("*.json")):
        name, saved = file.stem, json.loads(file.read_text("utf-8"))
        rows, known = saved["rows"], [r for r in saved["rows"] if r["right_passages"]]
        print(f"\n{name}: {len(rows)} questions with an answer, among {saved['passages']} passages")
        other = [r for r in known if "other language" in r["kind"]]
        for title, some in (("all", known), ("in another language", other)):
            print(f"  {title}: {len(some)} where the right passage is known and was searched")
            for search, ranking in SEARCHES.items():
                at = [place(row, ranking(row["lists"])) for row in some]
                found = [sum(p is not None and p <= top for p in at) for top in TOPS]
                shares = ", ".join(
                    f"{hits / len(some):.0%} in {top}"
                    for hits, top in zip(found, TOPS, strict=True)
                )
                average = sum(1 / p for p in at if p) / len(some)
                print(f"    {search:28} {shares}, mean reciprocal rank {average:.2f}")
        missed = [row for row in rows if not is_right(row["answer"], row["answers"])]
        print(f"  {len(rows) - len(missed)} right, {len(missed)} missed")
        count = Counter(map(lost_at, missed))
        for step in [*LOST, "passage unknown"]:
            print(f"    {count[step]:3} {step}: {LOST.get(step, '')}")
        steps = Counter()
        for row in rows:
            steps.update(row["steps"])
        print("  seconds:", {s: round(ms / len(rows) / 1000, 2) for s, ms in steps.items()})


if __name__ == "__main__":
    report() if sys.argv[1:] == ["report"] else run(sys.argv[1])
