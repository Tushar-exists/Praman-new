"""Builds the graph of the sample, and scores questions that need two passages, with it and without.

    PRAMAN_MODEL_URL=http://localhost:11434/v1 uv run python -m evals.graph read MODEL
    uv run python -m evals.graph score

`read` needs a language model behind an OpenAI-style address, and writes the links into the sample.
`score` needs only the real models of Praman."""

import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from praman import sample
from praman.config import Config
from praman.documents import split
from praman.engine import TOGETHER, Engine
from praman.evals import try_question
from praman.models import Models
from praman.settings import Settings
from praman.store import Store
from praman.writer import OWN, ModelChoice, Writer, read_links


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


if __name__ == "__main__":
    read(sys.argv[2]) if sys.argv[1:2] == ["read"] else score()
