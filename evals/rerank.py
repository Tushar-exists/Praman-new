"""How many passages to compare, when to look again, where, and how many to read.

    python -m evals.rerank            # every variant on half A, to choose with
    python -m evals.rerank confirm    # the one that was chosen on A, next to today's settings
    python -m evals.rerank scores     # first these two, with the models: a minute or two each.
    python -m evals.rerank reads      # They add what evals/signals.py had not saved
    python -m evals.rerank names      # does it help when the reranker sees the file name too?

It replays the pipeline on saved scores, so a variant takes no model.

The rule, written before the first run. A variant gets a point for each right answer and loses two
for each wrong one. Choose the best on A. Take it only if it also has more points on B, does no harm
when the first list is meaning search alone, and its changes over A and B are more than luck (sign
test, p < 0.05). A change that only saves time needs 20% less to compare, and no fewer points on
A or B.

What came out on 2 January 2027: no change. Never looking again had the most points on A, 41 instead
of 33, but did harm with meaning search alone: 28 instead of 34. So the next best went to B: looking
again only below -2. It had 40 points on A, and on B 11 instead of 17."""

import pickle
import random
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import zip_longest

from praman.confidence import chance, leads
from praman.models import Reader, Reranker
from praman.pipeline import _tidy
from praman.search.fuse import fuse
from praman.settings import Settings
from praman.store.documents import searchable

from .check import chance as luck
from .signals import SAVED, read
from .train_confidence import is_right

POINTS = {"right": 1, "wrong": -2}
NOW = Settings()
WEAK = {True: "always", False: "never"}
CHOSEN = -2  # the best `weak_below` on A


@dataclass(frozen=True)
class Plan:
    first: str = "joined"  # the list that is compared: joined or meaning
    compare: int = NOW.compare
    weak: str = "best"  # what is_weak looks at: best, gap, never or always
    weak_below: float = NOW.weak_below
    further: int = NOW.look_further
    where: str = "next"  # where a second look goes: next, each search, or meaning
    mix: float = 0.0  # how much a place in the first list counts next to the rerank score
    read: int = NOW.read


def halves() -> dict[str, list[dict]]:
    """A and B, with as many questions of every kind in each."""
    extra = [_extra("scores"), _extra("reads")]
    groups = defaultdict(list)
    for name in ("choose", "mlqa"):
        saved = pickle.loads((SAVED / f"{name}.pickle").read_bytes())
        for row in saved["questions"]:
            library, asked = saved["libraries"][row["library"]], row["question"]
            row |= {"set": name, "texts": library["texts"], "names": library["names"]}
            for part, more in zip(("rerank", "read"), extra, strict=True):
                row[part] = more.get(asked, {}) | row[part]
            groups[name, row["kind"], bool(row["answers"])].append(row)
    made, seed = {"A": [], "B": []}, random.Random(7)
    for _, rows in sorted(groups.items()):
        seed.shuffle(rows)
        for number, row in enumerate(rows):
            made["AB"[number % 2]].append(row)
    return made


def _extra(part: str) -> dict[str, dict]:
    file = SAVED / "rerank" / f"{part}.pickle"
    return pickle.loads(file.read_bytes()) if file.exists() else {}


def fill(part: str) -> None:
    """Scores or reads what a variant needs and nobody saved. It prints nothing about A or B."""
    model = Reranker() if part == "scores" else Reader()
    made, pairs, start = _extra(part), 0, time.time()
    for row in [row for rows in halves().values() for row in rows]:
        wanted = set()
        for first in ("joined", "meaning"):
            for plan in NEEDED[part]:
                gone = replay(row, replace(plan, first=first))
                wanted |= gone["missing" if part == "scores" else "unread"]
        if wanted:
            some, pairs = sorted(wanted), pairs + len(wanted)
            if isinstance(model, Reranker):
                texts = [row["texts"][i] for i in some]
                new = dict(zip(some, model.scores(row["question"], texts), strict=True))
            else:
                new = read(model, row["question"], some, row["texts"])
            made[row["question"]] = made.get(row["question"], {}) | new
    (SAVED / "rerank").mkdir(exist_ok=True)
    (SAVED / "rerank" / f"{part}.pickle").write_bytes(pickle.dumps(made))
    print(part, pairs, "pairs in", round(time.time() - start), "seconds")


def other(row: dict) -> bool:
    return row["kind"].startswith("other language")


def first_list(row: dict, name: str) -> list[int]:
    lists = [found for found in (row["words"], row["meaning"]) if found]
    return row["meaning"] if name == "meaning" else fuse(*lists) if len(lists) > 1 else lists[0]


def in_turn(*rankings: list[int]) -> list[int]:
    """The first of each list, then the second of each."""
    found = [i for together in zip_longest(*rankings) for i in together if i is not None]
    return list(dict.fromkeys(found))


def replay(row: dict, plan: Plan) -> dict:
    """What the pipeline would do. `missing`: how much of it was not saved."""
    fits, first = row["rerank"], first_list(row, plan.first)
    compared = first[: plan.compare]
    scored = sorted((fits[i] for i in compared if i in fits), reverse=True)
    sign = scored[0] if plan.weak != "gap" else scored[0] - scored[1] if len(scored) > 1 else 99
    weak = {"never": False, "always": True}.get(plan.weak, sign < plan.weak_below)
    if weak:
        ways = {"next": first, "meaning": row["meaning"]}
        way = ways.get(plan.where) or in_turn(row["meaning"], row["words"])
        rest = [i for i in way if i not in set(compared)][: plan.further]
        compared = compared + rest
    place = {i: at for at, i in enumerate(first)}
    worth = {i: fits[i] + plan.mix * 60 / (60 + place.get(i, 100)) for i in compared if i in fits}
    final = sorted(worth, key=lambda i: -worth[i])[: plan.read]
    known = [i for i in final if i in row["read"]]
    answer, sure = likeliest(row, known)
    good = is_right(answer, row["answers"])
    if sure < NOW.answer_above:
        outcome = "not answered" if row["answers"] else "refused"
    else:
        outcome = "right" if good else "wrong"
    missing = {i for i in compared if i not in fits}
    return {
        **{"outcome": outcome, "compared": len(compared), "weak": weak, "missing": missing},
        **{"unread": set(final) - set(known), "found": bool(set(final) & set(row["right"]))},
    }


def likeliest(row: dict, positions: list[int]) -> tuple[str, float]:
    answers, scores = [], []
    for i in positions:
        said, text = row["read"][i], row["texts"][i]
        start, end = _tidy(text, said["start"], said["end"])
        answers.append(text[start:end])
        scores.append(said["score"])
    chances = [
        chance(score, lead, row["rerank"][i]) if answer else 0.0
        for i, answer, score, lead in zip(
            positions, answers, scores, leads(answers, scores), strict=True
        )
    ]
    best = max(range(len(chances)), key=chances.__getitem__, default=None)
    return ("", 0.0) if best is None else (answers[best], round(chances[best], 3))


def points(results: list[dict]) -> int:
    return sum(POINTS.get(r["outcome"], 0) for r in results)


def show(name: str, rows: list[dict], plan: Plan, base: Plan) -> None:
    now, new = [replay(r, base) for r in rows], [replay(r, plan) for r in rows]
    count = Counter(r["outcome"] for r in new)
    moved = [
        POINTS.get(b["outcome"], 0) - POINTS.get(a["outcome"], 0)
        for a, b in zip(now, new, strict=True)
    ]
    up, down = sum(m > 0 for m in moved), sum(m < 0 for m in moved)
    answered = sum(bool(r["right"]) for r in rows)
    print(
        f"{name:34} {count['right']:4} {count['wrong']:4} {points(new):5} "
        f"{up:+4} {-down:+4} p={luck(up, down):.3f} "
        f"{sum(r['found'] for r in new) / max(1, answered):5.0%} "
        f"{sum(r['compared'] for r in new) / len(rows):5.1f} "
        f"{sum(r['weak'] for r in new) / len(rows):5.0%} "
        f"{sum(len(r['missing']) for r in new):5} {sum(bool(r['unread']) for r in new):5}"
    )


HEAD = (
    f"{'':34} {'right':>4} wrong points up down {'':7} found compared weak; not saved: "
    "scores, questions with a passage nobody read"
)


def variants() -> dict[str, Plan]:
    now = Plan()
    return {
        "now": now,
        **{f"compare {n}": replace(now, compare=n) for n in (10, 15, 30, 40, 50)},
        **{f"weak below {w}": replace(now, weak_below=w) for w in (-2, 0, 2, 4, 6)},
        **{f"weak: gap below {w}": replace(now, weak="gap", weak_below=w) for w in (1, 2, 4)},
        "no second look": replace(now, weak="never"),
        "always a second look": replace(now, weak="always"),
        **{f"look further {n}": replace(now, further=n) for n in (10, 20, 40)},
        "look: best of each search": replace(now, where="each search"),
        "look: meaning only": replace(now, where="meaning"),
        **{f"mix {m}": replace(now, mix=m) for m in (1.0, 3.0, 6.0)},
        **{f"read {n}": replace(now, read=n) for n in (1, 2, 4, 5, 6)},
    }


NEEDED = {  # the rest would take too long
    "scores": [
        plan
        for plan in variants().values()
        if plan.compare <= 20 and plan.further <= 30 and plan.read <= 3 and plan.mix <= 1
    ],
    "reads": [Plan(), replace(Plan(), weak_below=CHOSEN), replace(Plan(), read=2)],
}


def names() -> None:
    """Only English documents of half A: the other files have names that say nothing."""
    kinds = ("english", "english, no answer", "other language, English document")
    rows, model, named = [r for r in halves()["A"] if r["kind"] in kinds], Reranker(), []
    for row in rows:
        some = first_list(row, "joined")[: replay(row, Plan())["compared"]]
        texts = [searchable(row["names"][i], row["texts"][i]) for i in some]
        scores = dict(zip(some, model.scores(row["question"], texts), strict=True))
        named.append(row | {"rerank": scores})
    for name, some in (("text only", rows), ("with the file name", named)):
        # Looks again exactly where it did before, so that only the scores differ.
        plans = [replace(Plan(), weak=WEAK[replay(r, Plan())["weak"]]) for r in rows]
        made = [replay(row, plan) for row, plan in zip(some, plans, strict=True)]
        print(name, dict(Counter(r["outcome"] for r in made)), points(made), "points")
        print("  right passage is read:", sum(r["found"] for r in made), "of", len(rows))
        print("  questions with a passage nobody read:", sum(bool(r["unread"]) for r in made))


def confirm() -> None:
    made = halves()
    made["A and B"] = made["A"] + made["B"]
    for first in ("joined", "meaning"):
        now, chosen = Plan(first=first), Plan(first=first, weak_below=CHOSEN)
        for half, rows in made.items():
            kinds = {
                "all": rows,
                "same language": [r for r in rows if not other(r)],
                "other language": [r for r in rows if other(r)],
            }
            print(f"\n{half}, first list: {first}\n{HEAD}")
            for kind, some in kinds.items():
                show(f"{kind} ({len(some)}): now", some, now, now)
                show(f"{kind} ({len(some)}): below {CHOSEN}", some, chosen, now)


def main() -> None:
    if sys.argv[1:] == ["confirm"]:
        return confirm()
    if sys.argv[1:] == ["names"]:
        return names()
    if sys.argv[1:]:
        return fill(sys.argv[1])
    rows = halves()["A"]
    for first in ("joined", "meaning"):
        print(f"\nA, {len(rows)} questions, first list: {first}\n{HEAD}")
        for name, plan in variants().items():
            show(name, rows, replace(plan, first=first), Plan(first=first))


if __name__ == "__main__":
    main()
