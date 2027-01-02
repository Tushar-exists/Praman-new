"""Can meaning search be better without a new model? Tries ideas on the saved development signals.

    python -m evals.meaning               # every idea on half A, after evals/signals.py
    python -m evals.meaning confirm NAME  # one idea on half B. Once
    python -m evals.meaning speed         # time and memory of the exact search
    python -m evals.meaning fresh 1 5     # whole answers to new questions, part 1 of 5
    python -m evals.meaning report        # adds up the parts

The rule, written down before the first run. On half A the idea with the best mean of four numbers
is chosen: the mean reciprocal rank for questions in the language of their document and in another
one, in both files. It is taken only if on half B (1) it puts the right passage higher more often
than lower, by more than luck explains (sign test, p < 0.05), and (2) neither the same-language nor
the other-language questions have it less often in the first 5 or the first 20. An idea that stores
more must also gain 3 points of the questions in the first 20.

What came out: taking the language out of the vectors passed (1) and failed (2), so it was not
taken. Half B is used up. `fresh` asks the question that matters, on MLQA articles that no other
script uses: the idea is taken only with more right answers than luck explains (sign test,
p < 0.05) and no larger share of wrong ones, the same rule as in evals/unseen.py."""

import io
import json
import pickle
import random
import sys
import time
import zipfile
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import httpx
import numpy as np

from praman import pipeline
from praman.documents import sentences, split
from praman.library import Library
from praman.models import Embedder, Models, Reader, Reranker
from praman.search.graph import Graph
from praman.search.meaning import nearest
from praman.search.outline import Outline
from praman.search.words import WordIndex
from praman.settings import Settings
from praman.store.documents import searchable

from . import unseen
from .check import chance
from .development import LANGUAGES, XQUAD, _download
from .train_confidence import is_right

SAVED = Path("data/signals")
FILES = ("choose", "mlqa")
KINDS = ("same language", "other language")
CHOSEN = "no language, 20"
FRESH = 420  # new questions. For two in seven, the article is not among the documents
OF_ONE_ARTICLE = 3  # the most questions, each about another paragraph


def unit(rows: np.ndarray) -> np.ndarray:
    return rows / np.maximum(np.linalg.norm(rows, axis=-1, keepdims=True), 1e-9)


def load(name: str):
    return pickle.loads((SAVED / f"{name}.pickle").read_bytes())


class Background:
    """Sentences in 24 languages that are in no library: the examples of the order check."""

    def __init__(self):
        saved = load("orders")
        examples, vectors = saved["examples"], saved["example_vectors"]
        groups = defaultdict(list)
        for example, vector in zip(examples, vectors, strict=True):
            if example["from"] in ("written", "rules"):
                groups[example["order"], example["lang"]].append(vector)
        # The middle of each language, orders and rules apart, so that only the language differs.
        self.mean = np.mean([np.mean(v, axis=0) for v in groups.values()], axis=0)
        middles = []
        for order in (True, False):
            some = np.array([np.mean(v, axis=0) for (o, _), v in groups.items() if o == order])
            middles.append(some - some.mean(axis=0))
        self.language = np.linalg.svd(np.concatenate(middles), full_matrices=False)[2]
        places = defaultdict(list)
        for i, row in enumerate(saved["normal"]):
            if row["text"] in sentences(row["passage"]):
                places[row["passage"]].append(i)
        self.sentences = {p: saved["normal_vectors"][rows] for p, rows in places.items()}


def without(rows: np.ndarray, directions: np.ndarray) -> np.ndarray:
    return rows - (rows @ directions.T) @ directions


# Each idea gets the vectors and texts of a library and one question, and gives scores.
def today(v, q, texts, b):
    return v @ q


def centred(mean_of):
    def score(v, q, texts, b):
        mean = mean_of(v, b)
        return unit(v - mean) @ unit(q - mean)

    return score


def first_directions(count):
    def score(v, q, texts, b):
        mean = v.mean(axis=0)
        directions = np.linalg.svd(v - mean, full_matrices=False)[2][:count]
        return unit(without(v - mean, directions)) @ unit(without(q - mean, directions))

    return score


def no_language(count):
    def score(v, q, texts, b):
        directions = b.language[:count]
        return unit(without(v - b.mean, directions)) @ unit(without(q - b.mean, directions))

    return score


def less_language(count, kept, share=0.0):
    """Keeps a part of the language, and can look at the best sentence too."""

    def score(v, q, texts, b):
        directions = b.language[:count]

        def clean(rows):
            rows = rows - b.mean
            return unit(rows - (1 - kept) * (rows @ directions.T) @ directions)

        q, whole = clean(q), clean(v)
        scores = whole @ q
        if share:
            best = [
                max(clean(b.sentences[t]) @ q) if t in b.sentences else scores[i]
                for i, t in enumerate(texts)
            ]
            scores = (1 - share) * scores + share * np.array(best)
        return scores

    return score


def own_group(v, q, texts, b):
    """Groups of passages that are alike, found with k-means. Each loses its group's middle."""
    count = min(12, len(v) // 10)
    if count < 2:
        return v @ q
    middles = v[np.random.default_rng(0).choice(len(v), count, replace=False)]
    group = np.argmax(v @ middles.T, axis=1)
    for _ in range(20):
        group = np.argmax(v @ middles.T, axis=1)
        middles = unit(
            np.array(
                [v[group == g].mean(0) if (group == g).any() else middles[g] for g in range(count)]
            )
        )
    nearest_group = np.argmax(middles @ q)
    return unit(v - middles[group]) @ unit(q - middles[nearest_group])


def best_sentence(share):
    def score(v, q, texts, b):
        best = [
            max(b.sentences[t] @ q) if t in b.sentences else v[i] @ q for i, t in enumerate(texts)
        ]
        return (1 - share) * (v @ q) + share * np.array(best)

    return score


def feedback(count, share):
    def score(v, q, texts, b):
        best = np.argsort(-(v @ q), kind="stable")[:count]
        return v @ unit(q + share * v[best].mean(axis=0))

    return score


def less_common(share):
    """CSLS: a passage that is close to everything says little by being close to the question."""

    def score(v, q, texts, b):
        near = min(10, len(v) - 1)
        each = np.sort(v @ v.T, axis=1)[:, -near - 1 : -1].mean(axis=1)
        return v @ q - share * each

    return score


IDEAS = {
    "today": today,
    "library mean": centred(lambda v, b: v.mean(axis=0)),
    "fixed mean": centred(lambda v, b: b.mean),
    "library, 1 direction": first_directions(1),
    "library, 3 directions": first_directions(3),
    "no language, 3": no_language(3),
    "no language, 10": no_language(10),
    "no language, 20": no_language(20),
    "no language, 30": no_language(30),
    "no language, 44": no_language(44),
    "half of language, 10": less_language(10, 1 / 2),
    "half of language, 20": less_language(20, 1 / 2),
    "a third of language, 20": less_language(20, 1 / 3),
    "no language, 20, sentence": less_language(20, 0, 0.5),
    "half of it, sentence": less_language(20, 1 / 2, 0.5),
    "own group": own_group,
    "best sentence": best_sentence(1),
    "half best sentence": best_sentence(0.5),
    "feedback 3, half": feedback(3, 0.5),
    "feedback 1, half": feedback(1, 0.5),
    "less common, half": less_common(0.5),
    "less common": less_common(1),
}


def language_of_texts() -> tuple[dict[str, str], dict[str, str]]:
    """The language of each question and paragraph of XQuAD. Only used to report the kinds."""
    asked, written = {}, {}
    for language in LANGUAGES:
        for article in _download(XQUAD.format(language)):
            for paragraph in article["paragraphs"]:
                written[" ".join(paragraph["context"].split())] = language
                asked.update({q["question"]: language for q in paragraph["qas"]})
    return asked, written


def questions(half: str) -> list[dict]:
    """The questions whose right passage is known, with the file, and whether the language fits."""
    asked, written = language_of_texts()
    rows = []
    for name in FILES:
        saved = load(name)
        mine = [q for q in saved["questions"] if q["right"]]
        random.Random(7).shuffle(mine)
        middle = len(mine) // 2
        for q in mine[:middle] if half == "A" else mine[middle:]:
            library = saved["libraries"][q["library"]]
            kind = q["kind"]
            if kind == "translated document":
                text = " ".join(library["texts"][q["right"][0]].split())
                found = {language for whole, language in written.items() if text[:60] in whole}
                kind = KINDS[asked[q["question"]] not in found]
            elif kind not in KINDS:
                kind = KINDS[kind.startswith("other")]
            rows.append(q | {"file": name, "kind": kind, "library": library})
    return rows


def ranks(score, rows: list[dict], background: Background) -> np.ndarray:
    found = []
    for q in rows:
        library = q["library"]
        scores = score(library["vectors"], q["vector"], library["texts"], background)
        order = list(np.argsort(-scores, kind="stable"))
        found.append(1 + min(order.index(i) for i in q["right"]))
    return np.array(found)


def report(name: str, now: np.ndarray, before: np.ndarray, rows: list[dict]) -> None:
    cells, means = [], []
    for file in FILES:
        for kind in KINDS:
            mine = np.array([r["file"] == file and r["kind"] == kind for r in rows])
            here = now[mine]
            means.append((1 / here).mean())
            cells.append(f"{(here <= 5).sum():3} {(here <= 20).sum():3} {means[-1]:.3f}")
    better, worse = int((now < before).sum()), int((now > before).sum())
    luck = chance(better, worse)
    print(f"{name:22} {' | '.join(cells)} | {np.mean(means):.3f}  +{better} -{worse} p={luck:.3f}")


def compare(half: str, names: list[str]) -> None:
    background, rows = Background(), questions(half)
    print(f"Half {half}. In the first 5, in the first 20, mean reciprocal rank")
    for file in FILES:
        for kind in KINDS:
            print(f"  {file}, {kind}:", sum(r["file"] == file and r["kind"] == kind for r in rows))
    before = ranks(today, rows, background)
    for name in names:
        report(name, ranks(IDEAS[name], rows, background), before, rows)


def speed() -> None:
    for count in (1_000, 10_000, 100_000):
        vectors = unit(np.random.default_rng(0).normal(size=(count, 384)).astype("float32"))
        took = []
        for question in vectors[:50]:
            start = time.perf_counter()
            nearest(vectors, question, 100)
            took.append(1000 * (time.perf_counter() - start))
        print(f"{count} passages: {np.median(took):.2f} ms, {vectors.nbytes / 2**20:.0f} MB")


def fresh_questions() -> tuple[dict[str, str], list[dict]]:
    """Documents and questions of MLQA's development part. Left out: articles of SQuAD, of MLQA's
    test part, and those of the saved signals."""
    raw = httpx.get(unseen.MLQA, timeout=600).raise_for_status().content
    squad = (unseen.SQUAD, unseen.SQUAD.replace("dev", "train"))
    used = {plain(article["title"]) for address in squad for article in unseen._download(address)}
    seen = {q["question"] for q in load("mlqa")["questions"]}
    with zipfile.ZipFile(io.BytesIO(raw)) as folder:

        def read(part: str, document: str, question: str) -> list[tuple[str, str, dict]]:
            name = f"MLQA_V1/{part}/{part}-context-{document}-question-{question}.json"
            return [
                (a["title"], p["context"], q)
                for a in json.loads(folder.read(name))["data"]
                for p in a["paragraphs"]
                for q in p["qas"]
            ]

        used |= {plain(title) for title, _, _ in read("test", "en", "en")}
        title_of = {q["id"]: plain(title) for title, _, q in read("dev", "en", "en")}
        pools = {(d, q): read("dev", d, q) for d in unseen.LANGUAGES for q in unseen.LANGUAGES}
    for pool in pools.values():
        used |= {title_of.get(q["id"], "") for _, _, q in pool if q["question"] in seen}
    luck, documents, asked = random.Random(43), {}, []
    titles = sorted(set(title_of.values()) - used)
    missing = set(luck.sample(titles, len(titles) * 2 // 7))
    times, taken = Counter(), set()
    for pool in pools.values():
        luck.shuffle(pool)
    for number in range(FRESH):
        document, same = unseen.LANGUAGES[number % 7], number // 7 % 2
        others = [language for language in unseen.LANGUAGES if language != document]
        pool = pools[document, document if same else luck.choice(others)]
        while pool:
            _, context, q = pool.pop()
            title = title_of.get(q["id"], "")
            if title in titles and times[title] < OF_ONE_ARTICLE and q["id"] not in taken:
                break
        else:
            continue
        times[title] += 1
        taken.add(q["id"])
        answers = [] if title in missing else [q["answers"][0]["text"]]
        if answers:
            documents[f"{number}.md"] = context
        asked.append({"kind": KINDS[not same], "question": q["question"], "answers": answers})
    return documents, asked


def plain(title: str) -> str:
    return title.replace("_", " ").casefold()


def fresh(part: int, parts: int, most: int | None = None) -> None:
    """Answers each question three times: as older versions do, as new ones do, with the idea."""
    documents, asked = fresh_questions()
    count = Counter((q["kind"], bool(q["answers"])) for q in asked)
    print(len(documents), "documents,", dict(count), flush=True)
    background, rows = Background(), []
    models = Models(Embedder(), Reranker(), Reader(), lambda texts: [False] * len(texts))
    pairs = [(name, text) for name, whole in documents.items() for text in split(whole)][:most]
    written = [searchable(name, text) for name, text in pairs]
    library = Library(
        documents=[name for name, _ in pairs],
        texts=[text for _, text in pairs],
        vectors=models.embedder.passages(written),
        words=WordIndex(written),
        graph=Graph({}, []),
        outline=Outline([], {}),
    )

    def changed(vectors, question, k):
        scores = IDEAS[CHOSEN](vectors, question, library.texts, background)
        return [int(i) for i in np.argsort(-scores, kind="stable")[:k]]

    for q in asked[part - 1 :: parts][:most]:
        outcome = {}
        ways: list[tuple[str, Callable, Literal[1, 2]]] = [
            ("before", nearest, 1),  # how versions of format 1 join and judge
            ("today", nearest, 2),
            (CHOSEN, changed, 2),
        ]
        for name, search, version in ways:
            pipeline.nearest = search
            settings = Settings(format=version)
            answer = pipeline.ask(q["question"], library, settings, models).answer
            if answer is None:
                outcome[name] = "not answered" if q["answers"] else "refused"
            else:
                outcome[name] = "right" if is_right(answer, q["answers"]) else "wrong"
        rows.append(q | {"outcome": outcome})
    folder = SAVED / "meaning"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"fresh-{part}.json").write_text(json.dumps(rows), "utf-8")


def report_fresh() -> None:
    files = sorted((SAVED / "meaning").glob("fresh-*.json"))
    rows = [row for file in files for row in json.loads(file.read_text("utf-8"))]
    print(len(files), "parts,", len(rows), "questions")
    for kind in KINDS:
        for name in ("before", "today", CHOSEN):
            count = Counter(row["outcome"][name] for row in rows if row["kind"] == kind)
            print(f"{kind}, {name}: {dict(sorted(count.items()))}")
    right = {name: [r["outcome"][name] == "right" for r in rows] for name in ("today", CHOSEN)}
    wrong = {name: sum(r["outcome"][name] == "wrong" for r in rows) for name in right}
    better = sum(n and not t for t, n in zip(right["today"], right[CHOSEN], strict=True))
    worse = sum(t and not n for t, n in zip(right["today"], right[CHOSEN], strict=True))
    share = {name: wrong[name] / max(1, wrong[name] + sum(right[name])) for name in right}
    luck = chance(better, worse)
    print(f"newly right {better}, no longer right {worse}, p = {luck:.3f}, share wrong: {share}")
    print("TAKE" if luck < 0.05 and share[CHOSEN] <= share["today"] else "DON'T TAKE")


if __name__ == "__main__":
    wanted, *more = sys.argv[1:] or ["all"]
    if wanted == "speed":
        speed()
    elif wanted == "confirm":
        compare("B", ["today", *more])
    elif wanted == "fresh":
        fresh(*map(int, more or ("1", "1")))
    elif wanted == "report":
        report_fresh()
    else:
        compare("A", list(IDEAS))
