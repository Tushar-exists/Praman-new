"""Can better signs tell right answers from wrong ones? Needs no model, only the saved signals.

    python -m evals.reader FOLDER    # the folder with choose.pickle and mlqa.pickle

Every question is in half A, to choose with, or in half B, to confirm with. The new signs are:
the strongest rival may also stand in the same passage, apart from the answer, and the place of the
passage in the meaning search. They were the simplest of about 55 variants that did well on A.

The rule, written down before B was looked at. Take the new signs only if all of this is true on B,
with weights learned on A:
1. More right answers than today's signs, learned on the same questions, when both may give 10 wrong
   answers, and a sign test says that luck does this in less than 1 of 20 cases.
2. Also more right answers when both may give 25 wrong ones.
3. At the usual bar of 0.5, no more wrong answers than the product gives today."""

import math
import pickle
import random
import sys
from pathlib import Path

import numpy as np

from praman.confidence import RERANKED, leads
from praman.evals import highest_share
from praman.models import Span, best_span
from praman.pipeline import _tidy
from praman.search.fuse import fuse
from praman.settings import Settings

from .check import chance as luck
from .train_confidence import best_answers, learn

WIDE = 100


def product_reads(row: dict, settings: Settings) -> list[int]:
    """The passages that the product would read, by the saved scores."""
    ranking = fuse(*[found for found in (row["words"], row["meaning"]) if found])
    fits = row["rerank"]

    def best_of(count: int) -> list[int]:
        return sorted(ranking[:count], key=lambda i: -fits.get(i, -99))

    best = best_of(settings.compare)
    if fits.get(best[0], -99) < settings.weak_below:
        best = best_of(settings.compare + settings.look_further)
    return [i for i in best[: settings.read] if i in row["read"]]


def span_of(read: dict) -> Span:
    """What the product's own code makes of the saved numbers. They lack the first token, whose two
    numbers together are the score of "no answer here"."""
    starts = np.array([read["no_answer"], *read["starts"].astype(float)])
    ends = np.array([0.0, *read["ends"].astype(float)])
    inside = [None, *[1] * len(read["offsets"])]
    return best_span(starts, ends, [(0, 0), *read["offsets"]], inside)


def with_signs(row: dict, texts: list[str]) -> dict:
    """The answer of each passage that is read, with today's signs and with the new ones."""
    places = product_reads(row, Settings())
    spans = [span_of(row["read"][i]) for i in places]
    marks = [_tidy(texts[i], span.start, span.end) for i, span in zip(places, spans, strict=True)]
    answers = [texts[i][start:end] for i, (start, end) in zip(places, marks, strict=True)]
    scores = [span.score for span in spans]
    fits = [row["rerank"][i] for i in places]
    ranks = {passage: rank for rank, passage in enumerate(row["meaning"], 1)}
    stood = [math.log(ranks.get(i, WIDE + 1)) for i in places]
    clear = leads(answers, scores, [span.rival for span in spans])
    return {
        "today": list(zip(answers, scores, leads(answers, scores), fits, strict=True)),
        "new": list(zip(answers, scores, clear, fits, stood, strict=True)),
    }


def load(folder: Path) -> dict[str, list[dict]]:
    halves = {"A": [], "B": []}
    for name in ("choose", "mlqa"):
        saved = pickle.loads((folder / f"{name}.pickle").read_bytes())
        order = list(range(len(saved["questions"])))
        random.Random(20270102).shuffle(order)
        first = set(order[::2])
        for number, row in enumerate(saved["questions"]):
            texts = saved["libraries"][row["library"]]["texts"]
            halves["A" if number in first else "B"].append(
                {
                    **{"from": name, "kind": row["kind"], "answers": row["answers"]},
                    **with_signs(row, texts),
                }
            )
    return halves


def using(rows: list[dict], signs: str) -> list[dict]:
    """The rows as evals/train_confidence.py wants them."""
    return [{"signs": row[signs], "answers": row["answers"]} for row in rows]


def answer(rows: list[dict], signs: str, weights) -> list[tuple[float, bool]]:
    """For each question: the chance of its likeliest answer, and whether it is right."""
    return [(chance, right) for chance, right, _ in best_answers(using(rows, signs), weights)]


def unseen_fifths(rows: list[dict], signs: str) -> list[tuple[float, bool]]:
    made = [(0.0, False)] * len(rows)
    for part in range(5):
        weights = learn(using([row for i, row in enumerate(rows) if i % 5 != part], signs))
        made[part::5] = answer(rows[part::5], signs, weights)
    return made


def bar_for(made: list[tuple[float, bool]], allowed) -> float:
    """The lowest bar for which `allowed(wrong, answers)` is true."""
    bar, wrong = 1.1, 0
    for count, (chance, right) in enumerate(sorted(made, reverse=True), 1):
        wrong += not right
        if allowed(wrong, count):
            bar = chance
    return bar


def score(made: list[tuple[float, bool]], bar: float) -> tuple[int, int]:
    given = [right for chance, right in made if chance >= bar]
    return sum(given), len(given) - sum(given)


def show(rows: list[dict], made: dict[str, list[tuple[float, bool]]]) -> None:
    print("right answers, when this many may be wrong:", *range(0, 36, 5))
    for name, each in made.items():
        line = [score(each, bar_for(each, lambda w, _, k=k: w <= k))[0] for k in range(0, 36, 5)]
        print(f"  {name:22}", *line, "| at 0.5: {} right, {} wrong".format(*score(each, 0.5)))
    today, new = made["today, learned on A"], made["new"]
    for most in (10, 25):
        bars = [bar_for(each, lambda w, _, k=most: w <= k) for each in (today, new)]
        pairs = [
            (a[1] and a[0] >= bars[0], b[1] and b[0] >= bars[1])
            for a, b in zip(today, new, strict=True)
        ]
        better, worse = pairs.count((False, True)), pairs.count((True, False))
        print(f"  {most} wrong: {better} better, {worse} worse, p = {luck(better, worse):.3f}")
    for name, each in made.items():
        print(f"  {name}: is a chance of 70% right 70% of the time?", end=" ")
        for low in (0, 0.2, 0.4, 0.6, 0.8):
            near = [(c, right) for c, right in each if low <= c < low + 0.2 + (low == 0.8)]
            said = sum(c for c, _ in near) / max(1, len(near))
            print(f"{said:.0%}: {sum(right for _, right in near)}/{len(near)}", end="  ")
        print()
        kinds = {(row["from"], row["kind"]) for row in rows}
        for kind in sorted(kinds):
            part = [m for m, r in zip(each, rows, strict=True) if (r["from"], r["kind"]) == kind]
            print("   ", *kind, "{} right, {} wrong".format(*score(part, 0.5)), "of", len(part))


def main(folder: Path) -> None:
    halves = load(folder)
    a, b = halves["A"], halves["B"]
    weights = {signs: learn(using(a, signs)) for signs in ("today", "new")}
    on_a = {
        "product now": answer(a, "today", RERANKED),
        "today, learned on A": unseen_fifths(a, "today"),
        "new": unseen_fifths(a, "new"),
    }
    on_b = {
        "product now": answer(b, "today", RERANKED),
        "today, learned on A": answer(b, "today", weights["today"]),
        "new": answer(b, "new", weights["new"]),
    }
    print("weights:", weights)
    for half, rows, made in (("A (unseen fifths)", a, on_a), ("B", b, on_b)):
        print(
            f"\n{half}: {len(rows)} questions, {sum(bool(r['answers']) for r in rows)} answerable"
        )
        show(rows, made)
    print("\nThe bar with at most this share of wrong answers on A, tried on B:")
    for share in (0.2, 0.1, 0.05, 0.02):
        for name in on_a:
            bar = bar_for(on_a[name], lambda wrong, count, s=share: wrong <= s * count)
            right, wrong = score(on_b[name], bar)
            most = highest_share(wrong, right + wrong)
            print(f"  {share:.0%} {name:22} bar {bar:.3f}: {right} right, {wrong} wrong", end="")
            print(f" ({wrong / max(1, right + wrong):.0%}, could be {most:.0%})")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
