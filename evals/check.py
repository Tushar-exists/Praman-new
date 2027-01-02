"""Has the search become worse? Tries the sample's questions, and compares with the recorded run.

    uv run python -m evals.check                                  # the settings of a new key
    uv run python -m evals.check '{"rerank": false, "second_look": false}'

One question can change by luck, so this fails only when a change is bigger than the noise (sign
test, p < 0.05). It looks twice: at the questions that are no longer handled right, and at the
answers that became wrong, because a wrong answer is worse than none. With 50 questions it sees only
big changes, so it also lists every answer that became wrong. It compares with the run that is
recorded in the repo. Recording it again resets this, and small losses did add up that way: 17, 13
and then 11 right. So docs/RESULTS.md lists every step."""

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

BAD = {"not_answered", "wrong"}


def chance(worse: int, better: int) -> float:
    """How likely at least this many of the changes are for the worse, by luck alone."""
    changed = worse + better
    return sum(comb(changed, k) for k in range(worse, changed + 1)) / 2**changed


def compare(name: str, before: dict[str, str], now: dict[str, str], bad: set[str]) -> float:
    """Prints which questions went into `bad` or came out of it. Returns the chance of that."""
    worse = [q for q in before if before[q] not in bad and now[q] in bad]
    better = [q for q in before if before[q] in bad and now[q] not in bad]
    luck = chance(len(worse), len(better))
    print(f"{len(worse)} {name}, {len(better)} the other way. By luck alone: p = {luck:.3f}")
    for question in worse:
        print(f"  {name}: {question}")
    return luck


def main() -> None:
    settings = Settings(**json.loads(sys.argv[1])) if len(sys.argv) > 1 else Settings()
    recorded = json.loads(sample.RECORDED.read_text("utf-8"))["runs"][0]["attempts"]
    before = {attempt["question"]: attempt["outcome"] for attempt in recorded}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        config = Config(data=Path(folder))
        engine = Engine(config, Store(config), Models.load())
        attempts = try_all(engine, sample.create(engine), settings)
    now = {attempt["question"]: attempt["outcome"] for attempt in attempts}
    print()
    handled = compare("no longer handled right", before, now, BAD)
    wrong = compare("became wrong", before, now, {"wrong"})
    sys.exit(min(handled, wrong) < 0.05)


if __name__ == "__main__":
    main()
