"""Builds the graph of the sample, and scores questions that need two passages, with it and without.

    PRAMAN_MODEL_URL=http://localhost:11434/v1 uv run python -m evals.graph read MODEL
    uv run python -m evals.graph score
    uv run python -m evals.graph hops

`read` needs a language model behind an OpenAI-style address, and writes the links into the sample.
`score` needs only the real models of Praman.
`hops` needs no model. It takes real English questions that need two passages (HotpotQA) and links
made by a rule: a passage links its title to every other title that its text names. So it measures
the walk over the links, not how well a language model reads them."""

import json
import os
import random
import re
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from praman import sample
from praman.config import Config
from praman.documents import split
from praman.engine import TOGETHER, Engine
from praman.evals import try_question
from praman.models import Models
from praman.search.fuse import fuse
from praman.search.graph import Graph, same_as
from praman.search.words import WordIndex
from praman.settings import Settings
from praman.store import Store
from praman.writer import OWN, ModelChoice, Writer, read_links

from .check import chance

HOTPOT = (
    "https://datasets-server.huggingface.co/rows?dataset=hotpotqa/hotpot_qa"
    "&config=distractor&split=validation&length=100&offset="
)


def read(model: str) -> None:
    writer = Writer(ModelChoice(provider=OWN, model=model), os.environ["PRAMAN_MODEL_URL"])
    texts = split(sample.TEXT.read_text("utf-8"))
    passages = [{"id": i, "name": sample.NAME, "text": text} for i, text in enumerate(texts)]
    batches = [passages[i : i + TOGETHER] for i in range(0, len(passages), TOGETHER)]
    with ThreadPoolExecutor(4) as pool:
        links = [
            link for found in pool.map(lambda b: read_links(writer, b), batches) for link in found
        ]
    recorded = json.loads(sample.RECORDED.read_text("utf-8")) | {"links": links}
    text = json.dumps(recorded, ensure_ascii=False, indent=1)
    sample.RECORDED.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"{len(links)} links from {len(passages)} passages")


def score() -> None:
    questions = [{"id": 0, **q} for q in sample.test_questions("two")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), Models.load())
        sample.install(engine)
        key = engine.store.keys.find(sample.SECRET)
        assert key, "sample.install() makes it"
        library = engine.library(key["id"])
        for name, settings in {
            "graph off": Settings(),
            "graph, 1 step": Settings(graph=True),
            "graph, 2 steps": Settings(graph=True, graph_steps=2),
        }.items():
            attempts = [try_question(q, library, settings, engine.models) for q in questions]
            outcomes = [attempt.outcome for attempt in attempts]
            print(f"\n{name}: {outcomes.count('right')} right, {outcomes.count('wrong')} wrong")
            for attempt in attempts:
                print(f"  {attempt.outcome:13} {attempt.best} (expected {attempt.expected})")


def before(graph: Graph, things: set[int], steps: int, k: int) -> list[int]:
    """The score until 0.2: 1 / (step * links of the thing), whatever the way to that thing was."""
    scores: dict[int, float] = defaultdict(float)
    near, seen = things, set(things)
    for step in range(1, steps + 1):
        reached = set()
        for thing in near:
            for other, passage in graph._links[thing]:
                scores[passage] += 1 / (step * len(graph._links[thing]))
                reached.add(other)
        near = reached - seen
        seen |= reached
    return sorted(scores, key=lambda passage: (-scores[passage], passage))[:k]


def hops() -> None:
    """On how many questions are both right passages among the first 20?"""
    rows = []
    for offset in range(0, 600, 100):
        reply = httpx.get(f"{HOTPOT}{offset}", timeout=100).raise_for_status()
        rows += [row["row"] for row in reply.json()["rows"]]
    texts: dict[str, str] = {}
    for row in rows:
        for title, parts in zip(row["context"]["title"], row["context"]["sentences"], strict=True):
            texts.setdefault(title, "".join(parts))
    position = {title: i for i, title in enumerate(texts)}
    plain = {title: re.sub(r"\s*\(.*?\)", "", title) for title in texts}  # "Ed Wood (film)"
    first = {}
    for title in texts:
        first.setdefault(same_as(plain[title]), position[title])
    thing = {title: first[same_as(plain[title])] for title in texts}
    names = {thing[title]: plain[title] for title in reversed(texts)}
    every = Graph(names, [(i, i, 0) for i in names])
    links = [
        (thing[title], other, position[title])
        for title, text in texts.items()
        for other in every.named(text) - {thing[title]}
    ]
    graph = Graph(names, links)
    words = WordIndex([f"{title}. {text}" for title, text in texts.items()])
    print(f"{len(texts)} passages, {len(names)} things, {len(links)} links")

    random.Random(7).shuffle(rows)
    for half, some in {"A, to choose": rows[:300], "B, to confirm": rows[300:]}.items():
        hits = defaultdict(list)
        for row in some:
            right = {position[title] for title in row["supporting_facts"]["title"]}
            things, by_words = graph.named(row["question"]), words.search(row["question"], 100)
            lists = {
                "before": before(graph, things, 2, 100),
                "1 step": graph.search(things, 1, 100),
                "2 steps": graph.search(things, 2, 100),
            }
            hits["words"].append(right <= set(by_words[:20]))
            for name, found in lists.items():
                hits[name].append(right <= set(found[:20]))
                joined = fuse(by_words, found) if things else by_words
                hits[f"{name} + words"].append(right <= set(joined[:20]))
        print(f"\n{half}: both right passages in the first 20, of {len(some)} questions")
        for name, found in hits.items():
            print(f"  {name:16} {sum(found)}")
        for old, new in (
            ("before", "2 steps"),
            ("1 step", "2 steps"),
            ("words", "2 steps + words"),
        ):
            pairs = list(zip(hits[old], hits[new], strict=True))
            lost, won = pairs.count((True, False)), pairs.count((False, True))
            print(f"  {old} -> {new}: {won} won, {lost} lost, p = {chance(won, lost):.3f}")


if __name__ == "__main__":
    {"read": lambda: read(sys.argv[2]), "hops": hops}.get("".join(sys.argv[1:2]), score)()
