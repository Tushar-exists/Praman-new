"""Which way to join the searches gives the best order, and what does the user get from it?

    python -m evals.fusion codes    # once, 1 minute with the real model: vectors for `exact`
    python -m evals.fusion fill     # once, 10 minutes: what the replay needs and signals.py lacks
    python -m evals.fusion          # seconds, without a model

Two sets of questions. `saved`: those of evals/signals.py, where the steps after joining are played
again from the saved scores. `exact`: 480 made here, about a name or a number that stands in only
one passage, because people also search for those, and word search is the one that finds them.
Half A was used to choose between 51 ways, half B was looked at once, for the chosen one."""

import pickle
import random
import sys
from collections import Counter
from pathlib import Path

from praman.confidence import chance as chance_right
from praman.confidence import leads
from praman.pipeline import _tidy
from praman.search.fuse import K_TRUSTED, fuse, trusted
from praman.search.meaning import nearest
from praman.search.words import WordIndex, tokens
from praman.settings import Settings
from praman.store.documents import searchable

from .check import chance
from .train_confidence import is_right

SAVED = Path("data/signals")
CODES = SAVED / "fusion" / "codes.pickle"
FILLED = SAVED / "fusion" / "filled.pickle"
SETS = ("choose", "mlqa")
SETTINGS = Settings()
ASKED = (  # alone, in a sentence, and in a sentence of another language
    "{}",
    "What does the document say about {}?",
    "दस्तावेज़ में {} के बारे में क्या लिखा है?",
)


def load(name: str) -> dict:
    return pickle.loads((SAVED / f"{name}.pickle").read_bytes())


def rare(texts: list[str], luck: random.Random) -> list[tuple[str, str, int]]:
    """40 numbers and 40 names that stand in one passage only, as (kind, word, passage)."""
    count = Counter(word for text in texts for word in set(tokens(text)))
    found = {"number": [], "name": []}
    for position, text in enumerate(texts):
        before = ""
        for word in text.split():
            bare = word.strip("\"'.,;:!?()[]«»“”„’‘、。")
            # Only one word for tokens() too: no "1990-95", which word search sees as two.
            if len(bare) > 2 and len(tokens(bare)) == 1 and count[tokens(bare)[0]] == 1:
                if any(map(str.isdigit, bare)):
                    found["number"].append((bare, position))
                elif bare[0].isupper() and before[-1:].isalpha():  # not where a sentence begins
                    found["name"].append((bare, position))
            before = word
    return [(kind, *one) for kind, some in found.items() for one in luck.sample(some, 40)]


def codes() -> None:
    from praman.models import Embedder

    embedder, luck, rows = Embedder(), random.Random(11), []
    for name in SETS:
        library = load(name)["libraries"][0]
        for number, (kind, word, position) in enumerate(rare(library["texts"], luck)):
            for form, sentence in enumerate(ASKED):
                question = sentence.format(word)
                rows.append(
                    {"set": name, "number": number, "kind": kind, "form": form}
                    | {"question": question, "right": [position]}
                    | {"vector": embedder.question(question)}
                )
    CODES.parent.mkdir(parents=True, exist_ok=True)
    CODES.write_bytes(pickle.dumps(rows))
    print(len(rows), "questions")


def holders(index: WordIndex, question: str) -> list[set[int]]:
    """For each known word of the question, the passages that hold it."""
    asked = set(tokens(question)) & index.known
    return [set(index._bm25.get_scores([word]).nonzero()[0].tolist()) for word in asked]


WAYS = {
    "as before": lambda one: fuse(one["words"], one["meaning"]) if one["words"] else one["meaning"],
    "meaning alone": lambda one: one["meaning"],
    "trusted": lambda one: fuse(
        trusted(one["words"], one["holders"], one["index"].size), one["meaning"], k=K_TRUSTED
    ),
}


def questions() -> tuple[list[dict], list[dict]]:
    """The saved and the exact questions, each with its library, its index and its half."""
    saved, exact = [], []
    filled = pickle.loads(FILLED.read_bytes()) if FILLED.exists() else {}
    for name in SETS:
        made, opened = load(name), []
        for library in made["libraries"]:
            pairs = zip(library["names"], library["texts"], strict=True)
            index = WordIndex([searchable(title, text) for title, text in pairs])
            opened.append({"set": name, "texts": library["texts"], "index": index})
        order = list(range(len(made["questions"])))
        random.Random(3).shuffle(order)
        half_a = set(order[::2])
        for number, row in enumerate(made["questions"]):
            more = filled.get((name, row["question"]), {})
            row["rerank"] |= more.get("rerank", {})
            row["read"] |= more.get("read", {})
            saved.append(row | opened[row["library"]] | {"half": "A" if number in half_a else "B"})
        vectors, half_a = (
            made["libraries"][0]["vectors"],
            set(random.Random(3).sample(range(80), 40)),
        )
        for row in pickle.loads(CODES.read_bytes()):
            if row["set"] == name:
                index, asked = opened[0]["index"], row["question"]
                found = index.search(asked, 100) if index.can_match(asked) else []
                lists = {"words": found, "meaning": nearest(vectors, row["vector"], 100)}
                half = "A" if row["number"] in half_a else "B"
                exact.append(row | opened[0] | lists | {"half": half})
    for one in saved + exact:
        one["holders"] = holders(one["index"], one["question"]) if one["words"] else []
    return saved, exact


def compared(one: dict, ranking: list[int]) -> tuple[list[tuple[int, float]], bool]:
    """Reranking and the second look, as in praman/pipeline.py, from the saved scores."""

    def scored(positions):
        return [(p, one["rerank"][p]) for p in positions if p in one["rerank"]]

    first = sorted(scored(ranking[: SETTINGS.compare]), key=lambda pair: -pair[1])
    if first and first[0][1] >= SETTINGS.weak_below:
        return first, False
    most = SETTINGS.compare + SETTINGS.look_further
    further = scored(ranking[SETTINGS.compare : most])
    return sorted(first + further, key=lambda pair: -pair[1]), len(ranking) > SETTINGS.compare


def replay(one: dict, ranking: list[int]) -> dict:
    """What a user would get."""
    scored, second = compared(one, ranking)
    final = scored[: SETTINGS.read]
    missing = sum(p not in one["rerank"] for p in ranking[:50])
    missing += sum(p not in one["read"] for p, _ in final)
    answers, scores, fits = [], [], []
    for position, fit in final:
        if position in one["read"]:
            span, text = one["read"][position], one["texts"][position]
            start, end = _tidy(text, span["start"], span["end"])
            answers.append(text[start:end])
            scores.append(span["score"])
            fits.append(fit)
    signs = zip(answers, scores, leads(answers, scores), fits, strict=True)
    chances = [(chance_right(s, lead, fit) if a else 0.0, a) for a, s, lead, fit in signs]
    sure, answer = max(chances, key=lambda pair: pair[0], default=(0.0, ""))
    outcome = "silent"
    if answer and round(sure, 3) >= SETTINGS.answer_above:
        outcome = "right" if is_right(answer, one["answers"]) else "wrong"
    read = bool({p for p, _ in final} & set(one["right"]))
    return {"outcome": outcome, "read": read, "second": second, "missing": missing}


def measure(some: list[dict], way) -> list[dict]:
    rows = []
    for one in some:
        ranking, right = way(one), set(one["right"])
        place = next((at for at, p in enumerate(ranking, 1) if p in right), 999)
        rows.append({"place": place} | (replay(one, ranking) if "rerank" in one else {}))
    return rows


def show(title: str, some: list[dict]) -> None:
    known = sum(bool(one["right"]) for one in some)
    print(f"\n{title}: {len(some)} questions, {known} where the right passage is known")
    before = measure(some, WAYS["as before"])
    for name, way in WAYS.items():
        rows = measure(some, way)
        places = [row["place"] for row in rows]
        text = f"  {name:14} in 5: {sum(p <= 5 for p in places):3}, in 20: "
        text += f"{sum(p <= 20 for p in places):3}, MRR "
        text += f"{sum(1 / p for p in places if p < 999) / known:.2f}"
        if "outcome" in rows[0]:
            count = Counter(row["outcome"] for row in rows)
            given = count["right"] + count["wrong"]
            text += f" | read {sum(row['read'] for row in rows)}, right {count['right']}"
            text += f", wrong {count['wrong']} ({count['wrong'] / given:.1%} of the given)"
            text += f", second looks {sum(row['second'] for row in rows)}"
            text += f", not saved {sum(row['missing'] for row in rows)}"
        print(text)
        if name == "trusted":
            signs = {"in 5": lambda row: row["place"] <= 5}
            if "outcome" in rows[0]:
                signs["read"] = lambda row: row["read"]
                signs["right"] = lambda row: row["outcome"] == "right"
                signs["wrong"] = lambda row: row["outcome"] == "wrong"
            for sign, holds in signs.items():
                pairs = [(holds(old), holds(new)) for old, new in zip(before, rows, strict=True)]
                more, fewer = pairs.count((False, True)), pairs.count((True, False))
                luck = chance(max(more, fewer), min(more, fewer))
                print(f"    {sign}: {more} more, {fewer} fewer, by luck alone p = {luck:.3f}")


def report() -> None:
    saved, exact = questions()
    for half in "AB":
        some = [one for one in saved if one["half"] == half]
        show(f"{half}, saved", some)
        show(f"{half}, choose", [one for one in some if one["set"] == "choose"])
        for kind in ("same language", "other language"):
            show(f"{half}, mlqa, {kind}", [one for one in some if one["kind"] == kind])
        for form, sentence in enumerate(ASKED):
            asked = [one for one in exact if one["half"] == half and one["form"] == form]
            show(f"{half}, exact, {sentence}", asked)


def fill() -> None:
    """Scores and reads the passages that a way of joining brings up, and that were not saved."""
    from praman.models import Reader, Reranker

    from .signals import read

    saved, _ = questions()
    filled = pickle.loads(FILLED.read_bytes()) if FILLED.exists() else {}
    reranker, reader = Reranker(), Reader()
    for what in ("rerank", "read"):
        for one in saved:
            lists = [way(one)[:50] for way in WAYS.values()]
            if what == "read":
                lists = [[p for p, _ in compared(one, o)[0][: SETTINGS.read]] for o in lists]
            need = sorted({p for some in lists for p in some} - set(one[what]))
            if need:
                texts, asked = one["texts"], one["question"]
                if what == "rerank":
                    scores = reranker.scores(asked, [texts[p] for p in need])
                    new = dict(zip(need, scores, strict=True))
                else:
                    new = read(reader, asked, need, texts)
                one[what] |= new
                filled.setdefault((one["set"], asked), {}).setdefault(what, {}).update(new)
        FILLED.write_bytes(pickle.dumps(filled))


if __name__ == "__main__":
    {"codes": codes, "fill": fill, "": report}[" ".join(sys.argv[1:])]()
