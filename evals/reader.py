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

import pickle
import random
import sys
from pathlib import Path

import numpy as np

from praman.confidence import NOBODY, RERANKED, leads
from praman.evals import highest_share
from praman.models import MAX_ANSWER_TOKENS
from praman.pipeline import _tidy
from praman.search.fuse import fuse
from praman.settings import Settings

from .check import chance as luck
from .train_confidence import is_right

WIDE = 100
TODAY, NEW = ("reader", "lead", "rerank"), ("reader", "clear", "rerank", "place")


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


def rival_inside(read: dict) -> float:
    """The score of the best words of this passage that lie fully before or after the answer."""
    starts, ends = read["starts"].astype(float), read["ends"].astype(float)
    every = np.ones((len(starts), len(starts)), bool)
    allowed = np.triu(every) & ~np.triu(every, MAX_ANSWER_TOKENS)
    scores = np.where(allowed, starts[:, None] + ends[None, :] - read["no_answer"], -np.inf)
    first, last = np.unravel_index(np.argmax(scores), scores.shape)
    before, after = scores[:first, :first], scores[last + 1 :, last + 1 :]
    return max([NOBODY, *(float(part.max()) for part in (before, after) if part.size)])


def candidates(row: dict, texts: list[str]) -> list[dict]:
    """The answer of each passage that is read, with its signs."""
    places, answers = product_reads(row, Settings()), []
    for i in places:
        start, end = _tidy(texts[i], row["read"][i]["start"], row["read"][i]["end"])
        answers.append(texts[i][start:end])
    scores = [row["read"][i]["score"] for i in places]
    found = []
    for i, answer, score, lead in zip(places, answers, scores, leads(answers, scores), strict=True):
        place = row["meaning"].index(i) + 1 if i in row["meaning"] else WIDE + 1
        found.append(
            {
                **{"answer": answer, "right": is_right(answer, row["answers"])},
                **{"reader": score, "lead": lead, "rerank": row["rerank"][i]},
                "clear": min(lead, score - rival_inside(row["read"][i])),
                "place": float(np.log(place)),
            }
        )
    return found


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
                    "found": candidates(row, texts),
                }
            )
    return halves


def learn(rows: list[dict], signs: tuple) -> np.ndarray:
    """Logistic regression, as in train_confidence.py, for any number of signs."""
    found = [one for row in rows for one in row["found"]]
    x = np.array([[1.0, *(one[sign] for sign in signs)] for one in found])
    y = np.array([one["right"] for one in found], float)
    size = np.array([1.0, *x[:, 1:].std(axis=0)])
    x, weights = x / size, np.zeros(len(size))
    small = np.diag([1e-6, *[1.0] * len(signs)])
    for _ in range(30):
        p = 1 / (1 + np.exp(-x @ weights))
        bend = x.T @ (x * (p * (1 - p))[:, None]) + small
        weights -= np.linalg.solve(bend, x.T @ (p - y) + small @ weights)
    return weights / size


def answer(rows: list[dict], signs: tuple, weights) -> list[tuple[float, bool]]:
    """For each question: the chance of its likeliest answer, and whether it is right."""
    made = []
    for row in rows:
        sums = [
            weights[0] + sum(w * one[sign] for w, sign in zip(weights[1:], signs, strict=True))
            for one in row["found"]
        ]
        chances = [
            1 / (1 + np.exp(-total)) if one["answer"] else 0.0
            for total, one in zip(sums, row["found"], strict=True)
        ]
        best = int(np.argmax(chances))
        made.append((float(chances[best]), row["found"][best]["right"]))
    return made


def unseen_fifths(rows: list[dict], signs: tuple) -> list[tuple[float, bool]]:
    made = [(0.0, False)] * len(rows)
    for part in range(5):
        weights = learn([row for i, row in enumerate(rows) if i % 5 != part], signs)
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
    weights = {signs: learn(a, signs) for signs in (TODAY, NEW)}
    on_a = {
        "product now": answer(a, TODAY, RERANKED),
        "today, learned on A": unseen_fifths(a, TODAY),
        "new": unseen_fifths(a, NEW),
    }
    on_b = {
        "product now": answer(b, TODAY, RERANKED),
        "today, learned on A": answer(b, TODAY, weights[TODAY]),
        "new": answer(b, NEW, weights[NEW]),
    }
    print("weights:", {signs: w.round(3).tolist() for signs, w in weights.items()})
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
