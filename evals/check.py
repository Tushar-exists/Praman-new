"""Has the search become worse? Tries the sample's questions, and compares with the recorded run.

    uv run python -m evals.check                                  # the settings of a new key
    uv run python -m evals.check '{"rerank": false, "second_look": false}'

One question can change by luck, so this fails only when the change is bigger than the noise: many
more questions became worse than better (sign test, p < 0.05)."""

import json
import sys
import tempfile
from math import comb
from pathlib import Path

from praman import sample
from praman.config import Config
from praman.engine import Engine
from praman.models import Models
from praman.settings import Settings
from praman.store import Store

from .record_sample import try_all

GOOD = {"right", "refused"}


def chance(worse: int, better: int) -> float:
    """How likely at least this many of the changes are for the worse, by luck alone."""
    changed = worse + better
    return sum(comb(changed, k) for k in range(worse, changed + 1)) / 2**changed


def main() -> None:
    settings = Settings(**json.loads(sys.argv[1])) if len(sys.argv) > 1 else Settings()
    recorded = json.loads(sample.RECORDED.read_text("utf-8"))["runs"][0]["attempts"]
    before = {attempt["question"]: attempt["outcome"] in GOOD for attempt in recorded}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), Models.load())
        attempts = try_all(engine, sample.create(engine), settings)
    now = {attempt["question"]: attempt["outcome"] in GOOD for attempt in attempts}
    worse = [question for question in before if before[question] and not now[question]]
    better = [question for question in before if now[question] and not before[question]]
    luck = chance(len(worse), len(better))
    print(f"\nHandled right: {sum(now.values())} of {len(now)}, recorded: {sum(before.values())}.")
    print(f"{len(better)} better, {len(worse)} worse. By luck alone: p = {luck:.3f}")
    for question in worse:
        print(f"  worse: {question}")
    sys.exit(luck < 0.05)


if __name__ == "__main__":
    main()
