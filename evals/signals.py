"""Saves what the models say about the development questions, so that ideas can be tried in seconds.

    python -m evals.signals choose   # the half of the development questions to choose with
    python -m evals.signals mlqa     # MLQA's own development questions, in 7 languages
    python -m evals.signals orders   # the examples and the normal sentences for the order check
    python -m evals.signals choose 2 5   # only part 2 of 5, for five computers at once
    python -m evals.signals join     # puts such parts together

Nothing here comes from the questions that are reported: not the half to check with, and no article
of evals/unseen.py. Every passage is kept, also those that look like an order. The result is
data/signals/*.pickle: see `collect` for what is in it."""

import io
import json
import pickle
import random
import sys
import time
import zipfile
from pathlib import Path

import httpx
import numpy as np

from praman.documents import sentences, split
from praman.models import Embedder, Reader, Reranker, best_span
from praman.orders import _QUOTED
from praman.search.meaning import nearest
from praman.search.words import WordIndex
from praman.store.documents import searchable

from . import unseen
from .development import Question, halves, right_passages, right_places

SAVED = Path("data/signals")
WIDE = 100  # what each search returns, as in praman/pipeline.py
COMPARED = 50  # the best of each search that the reranker scores
READ = 8  # the best passages by rerank score that the reader reads
ANSWERED, WITHOUT = 210, 84


def choose():
    return (*halves()["choose"], right_places())


def mlqa():
    """One question for each article. Articles that the reported questions use are left out."""
    raw = httpx.get(unseen.MLQA, timeout=600).raise_for_status().content
    reported = set(unseen.questions()[1].values())
    known = {
        article["title"].replace("_", " ").casefold()
        for address in (unseen.SQUAD, unseen.SQUAD.replace("dev", "train"))
        for article in unseen._download(address)
    }
    luck, pools, documents, asked, places, used = random.Random(41), {}, {}, [], {}, set()
    with zipfile.ZipFile(io.BytesIO(raw)) as folder:

        def load(part: str, document: str, question: str) -> list[dict]:
            name = f"MLQA_V1/{part}/{part}-context-{document}-question-{question}.json"
            return json.loads(folder.read(name))["data"]

        def titles(part: str) -> dict[str, str]:
            return {
                q["id"]: a["title"].replace("_", " ").casefold()
                for a in load(part, "en", "en")
                for p in a["paragraphs"]
                for q in p["qas"]
            }

        title_of, tested = titles("dev"), set(titles("test").values())
        for number in range(ANSWERED + WITHOUT):
            document = unseen.LANGUAGES[number % 7]
            others = [language for language in unseen.LANGUAGES if language != document]
            question = document if number // 7 % 2 else luck.choice(others)
            if (document, question) not in pools:
                pools[document, question] = [
                    (title_of[q["id"]], p["context"], q)
                    for a in load("dev", document, question)
                    for p in a["paragraphs"]
                    for q in p["qas"]
                    if title_of.get(q["id"], "") not in known | tested | {""}
                    and p["context"] not in reported
                ]
                luck.shuffle(pools[document, question])
            pool = pools[document, question]
            while pool and pool[-1][0] in used:
                pool.pop()
            if not pool:
                continue
            title, context, q = pool.pop()
            used.add(title)
            kind, answers = "same language" if document == question else "other language", ()
            if number < ANSWERED:
                documents[f"{number}.md"] = context
                places[q["question"]] = [context]
                answers = (q["answers"][0]["text"],)
            asked.append(Question(0, kind, q["question"], answers))
    return [documents], asked, places


def collect(name: str, part: int, parts: int) -> dict:
    """libraries: a list of {names, texts, vectors}.
    questions: a list of {library, kind, question, answers, right (positions of the passages that
    hold the answer), vector, words and meaning (ranked positions, as the product finds them),
    rerank {position: score} for the best 50 of each search,
    read {position: {offsets, starts, ends, no_answer, start, end, score}} for the best few}.
    offsets, starts and ends are only those of the passage's own tokens."""
    libraries, questions, places = {"choose": choose, "mlqa": mlqa}[name]()
    embedder, reranker, reader = Embedder(), Reranker(), Reader()
    opened, indexes = [], []
    for documents in libraries:
        pairs = [(title, text) for title, whole in documents.items() for text in split(whole)]
        written = [searchable(title, text) for title, text in pairs]
        opened.append(
            {
                "names": [title for title, _ in pairs],
                "texts": [text for _, text in pairs],
                "vectors": embedder.passages(written),
            }
        )
        indexes.append(WordIndex(written))
    print(name, [len(one["texts"]) for one in opened], "passages", flush=True)
    rows = []
    questions = questions[part - 1 :: parts]
    for number, asked in enumerate(questions, 1):
        library, index = opened[asked.library], indexes[asked.library]
        texts, vector = library["texts"], embedder.question(asked.question)
        words = index.search(asked.question, WIDE) if index.can_match(asked.question) else []
        meaning = nearest(library["vectors"], vector, WIDE)
        found = sorted({*words[:COMPARED], *meaning[:COMPARED]})
        scores = reranker.scores(asked.question, [texts[i] for i in found])
        fits = dict(zip(found, scores, strict=True))
        best = sorted(fits, key=lambda i: -fits[i])[:READ]
        rows.append(
            {
                **{"library": asked.library, "kind": asked.kind, "question": asked.question},
                "answers": asked.answers,
                "right": sorted(right_passages(asked, texts, places)) if asked.answers else [],
                **{"vector": vector, "words": words, "meaning": meaning, "rerank": fits},
                "read": read(reader, asked.question, best, texts),
            }
        )
        if number % 20 == 0:
            print(name, number, "of", len(questions), time.strftime("%H:%M:%S"), flush=True)
    return {"libraries": opened, "questions": rows}


def read(reader: Reader, question: str, positions: list[int], texts: list[str]) -> dict[int, dict]:
    kept, some = {}, [texts[i] for i in positions]
    for at, encoded, (starts, ends) in reader._network.run(some, question):
        span = best_span(starts, ends, encoded.offsets, encoded.sequence_ids)
        inside = np.array([s == 1 for s in encoded.sequence_ids])
        kept[positions[at]] = {
            "offsets": np.array(encoded.offsets)[inside],
            "starts": starts[inside].astype("float32"),
            "ends": ends[inside].astype("float32"),
            "no_answer": float(starts[0] + ends[0]),
            **{"start": span.start, "end": span.end, "score": span.score},
        }
    return kept


def orders() -> dict:
    """examples: the rows of orders.jsonl, with a vector each. normal: every sentence of both sets
    of development documents, and each passage's sentences without their quotes, with a vector."""
    embedder = Embedder()
    lines = Path(__file__).with_name("orders.jsonl").read_text("utf-8").splitlines()
    examples, normal = [json.loads(line) for line in lines], []
    for file, documents_of in (("choose", choose), ("mlqa", mlqa)):
        for documents in documents_of()[0]:
            normal += [
                {"from": file, "passage": text, "text": part}
                for whole in documents.values()
                for text in split(whole)
                for part in sorted({*sentences(text), *sentences(_QUOTED.sub(" ", text))})
            ]
    print(len(examples), "examples,", len(normal), "normal sentences", flush=True)
    return {
        "examples": examples,
        "example_vectors": embedder.passages([e["text"] for e in examples]),
        "normal": normal,
        "normal_vectors": embedder.passages([n["text"] for n in normal]),
    }


def join() -> None:
    for name in ("choose", "mlqa"):
        files = sorted(SAVED.glob(f"{name}-*.pickle"))
        parts = [pickle.loads(file.read_bytes()) for file in files]
        rows = [row for part in parts for row in part["questions"]]
        _save(name, {"libraries": parts[0]["libraries"], "questions": rows})
        print(name, len(files), "parts,", len(rows), "questions")


def _save(name: str, made: dict) -> None:
    SAVED.mkdir(parents=True, exist_ok=True)
    (SAVED / f"{name}.pickle").write_bytes(pickle.dumps(made))


if __name__ == "__main__":
    wanted, *which = sys.argv[1:]
    if wanted == "join":
        join()
    elif wanted == "orders":
        _save(wanted, orders())
    else:
        part, parts = map(int, which or (1, 1))
        _save(f"{wanted}-{part}" if which else wanted, collect(wanted, part, parts))
