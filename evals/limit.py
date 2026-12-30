"""Does the limit on wrong answers hold? Measured on SQuAD 2.0, a public test in English with many
questions that have no answer.

    uv run python -m evals.limit 300

It downloads the test (4 MB) and takes about 7 seconds for a question on a laptop. The threshold
is chosen on one half of the questions. The numbers printed come from the other half."""

import json
import random
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

import httpx

from praman import evals
from praman.config import Config
from praman.engine import Engine
from praman.models import Models
from praman.settings import Settings
from praman.store import Store

SQUAD = "https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json"


def main(count: int) -> None:
    articles = httpx.get(SQUAD, timeout=60).raise_for_status().json()["data"]
    chosen = random.Random(11).sample(articles, 6)
    questions = [
        {"question": q["question"], "answer": q["answers"][0]["text"] if q["answers"] else None}
        for article in chosen
        for paragraph in article["paragraphs"]
        for q in paragraph["qas"]
    ]
    random.Random(11).shuffle(questions)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), Models.load())
        key_id = engine.store.keys.create("SQuAD")[0]
        for article in chosen:
            text = "\n\n".join(paragraph["context"] for paragraph in article["paragraphs"])
            engine.add_document(key_id, f"{article['title']}.md", text.encode())
        library, attempts = engine.library(key_id), []
        for number, question in enumerate(questions[:count]):
            row = {"id": number, "used_to_choose": 0, **question}
            attempts.append(asdict(evals.try_question(row, library, Settings(), engine.models)))
            if number % 20 == 19:
                print(number + 1, flush=True)
    rows = [{**a, "answer": a["expected"], "used_to_choose": 0} for a in attempts]
    print(f"{len(library.texts)} passages from {', '.join(a['title'] for a in chosen)}")
    outcomes = [a["outcome"] for a in attempts]
    print("Limit off, all questions:", {name: outcomes.count(name) for name in evals.OUTCOMES})
    for limit in (5, 10, 20):
        print(json.dumps(evals.find_limit(limit, *evals.split(rows))))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
