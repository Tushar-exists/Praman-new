"""Records the test runs of the sample, and the questions of the home page, with the real models.

    uv run python -m evals.record_sample

It takes about 15 minutes on a laptop. Links of the graph are kept from the file, because reading
them needs a language model: see evals/graph.py."""

import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from praman import pipeline, sample
from praman.config import Config
from praman.engine import Engine
from praman.evals import try_question
from praman.models import Models
from praman.settings import Settings
from praman.store import Store

RUNS = [
    Settings(),
    Settings(rerank=False, second_look=False),
]
PICTURE = [  # for the home page: an answer, one in another language, and a refusal
    "Which navy vessel is assigned to pick up the astronauts after they come down in the ocean?",
    "¿Cuánto pesa la cámara de televisión que filmará en la superficie lunar?",
    "How many parachutes slow the capsule before it hits the water?",
]


def show(question: str, settings: Settings, library, models: Models) -> dict:
    result = pipeline.ask(question, library, settings, models)
    proof = result.proof
    return {
        "question": question,
        "reranked": settings.rerank,
        "found": result.lists.get("fuse") or next(iter(result.lists.values())),
        "compared": result.lists.get("second_look") or result.lists.get("rerank") or [],
        "read": result.lists["final"],
        "proof": proof
        and {
            "position": result.lists["final"][proof["source"] - 1],
            "before": proof["before"],
            "answer": result.answer,
            "after": proof["after"],
        },
        "best_text": result.sources[0].text,
        "seconds": round(sum(result.timings_ms.values()) / 1000, 1),
    }


def try_all(engine: Engine, key_id: str, settings: Settings) -> list[dict]:
    """What happened to each test question of the sample."""
    library, attempts = engine.library(key_id), []
    for question in engine.store.tests.questions(key_id):
        attempt = asdict(try_question(question, library, settings, engine.models))
        attempt.pop("question_id")
        attempts.append(attempt)
        print(f"{attempt['outcome']:13} {attempt['question']} -> {attempt['best']}", flush=True)
    return attempts


def main() -> None:
    models = Models.load()
    old = json.loads(sample.RECORDED.read_text("utf-8")) if sample.RECORDED.exists() else {}
    recorded = {"links": old.get("links", []), "runs": [], "picture": []}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), models)
        key_id = sample.create(engine)
        library = engine.library(key_id)
        recorded["picture"] = [show(q, s, library, models) for q in PICTURE for s in RUNS]
        for settings in RUNS:
            attempts = try_all(engine, key_id, settings)
            run = {"at": int(time.time()), "settings": settings.model_dump(), "attempts": attempts}
            recorded["runs"].append(run)
    text = json.dumps(recorded, ensure_ascii=False, indent=1)
    sample.RECORDED.write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
