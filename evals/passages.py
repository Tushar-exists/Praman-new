"""Do other passages give better answers? Cuts the development documents in several ways, and asks
every question with the settings of a new key. Judged by the answers: a larger passage is always
easier to find.

    python -m evals.passages choose now        # one set (choose or mlqa) and one way to cut
    python -m evals.passages mlqa 160 1 2      # only part 1 of 2
    python -m evals.passages report A          # the half to choose a way with
    python -m evals.passages report B 160      # the other half, for the one way that was chosen

Not 220 words: with the longest rest of a section that is 300, over 600 tokens in Arabic, Greek or
Hindi, and the models read 512. Headings in front of what is read can't be judged here: these
documents have almost none.

The rule was written before the first run. On half A, choose the way with the most right answers,
of those with at least 3 more right ones than "now" and no more wrong ones. Take it when it also
has more right and no more wrong ones on half B, and p < 0.05 for the right ones of both halves.

Tried before, without new model runs: search by sentence and read the whole passage. On half A the
right passage came into the first 5 for 60 instead of 52 of 72 questions of `choose`, but the
answers were the same (42 and 42 right, and 45 and 45 on `mlqa`), for 5 times the vectors."""

import json
import random
import subprocess
import sys
import time
from collections import Counter
from types import ModuleType

from praman import documents
from praman.evals import judge
from praman.library import Library
from praman.models import Models
from praman.pipeline import ask
from praman.search.graph import Graph
from praman.search.outline import Outline
from praman.search.words import WordIndex, same
from praman.settings import Settings
from praman.store.documents import searchable

from . import signals
from .check import chance
from .development import right_passages

SAVED = signals.SAVED / "passages"
WAYS = ("before", "now", "60", "160", "overlap")
BEFORE = "a3282cd"  # the last commit with the older cuts
TAIL = documents.TAIL / documents.WORDS


def cutter(way: str):
    """A function from the text of a document to its passages."""
    if way == "before":
        name = f"{BEFORE}:praman/documents.py"
        code = subprocess.run(["git", "show", name], capture_output=True, check=True).stdout
        older = ModuleType("praman.older_documents")
        older.__package__ = "praman"
        exec(code, older.__dict__)  # noqa: S102 - our own code
        return older.split
    if way.isdigit():
        documents.WORDS, documents.TAIL = int(way), round(int(way) * TAIL)
    return with_overlap if way == "overlap" else documents.split


def with_overlap(text: str) -> list[str]:
    """Each passage begins with the last sentence of the one before it, in the same section."""
    passages, sections = documents.split(text), documents._sections(text)
    found = passages[:1]
    for before, passage in zip(passages, passages[1:], strict=False):
        if any(before in section and passage in section for section in sections):
            passage = f"{documents.sentences(before)[-1]} {passage}"
        found.append(passage)
    return found


def measure(name: str, way: str, part: int, parts: int) -> list[dict]:
    libraries, questions, places = {"choose": signals.choose, "mlqa": signals.mlqa}[name]()
    cut, models, opened = cutter(way), Models.load(), []
    for files in libraries:
        pairs = [(title, text) for title, whole in files.items() for text in cut(whole)]
        written, start = [searchable(*pair) for pair in pairs], time.perf_counter()
        vectors = models.embedder.passages(written)
        print(len(pairs), "passages,", round(time.perf_counter() - start), "s to embed", flush=True)
        names, texts = map(list, zip(*pairs, strict=True))
        words = WordIndex(written)
        opened.append(Library(names, texts, vectors, words, Graph({}, []), Outline([], {})))
    rows = []
    for number, asked in list(enumerate(questions))[part - 1 :: parts]:
        library = opened[asked.library]
        result = ask(asked.question, library, Settings(), models)
        expected = next((a for a in asked.answers if same(result.best or "", a)), None)
        expected = expected or next(iter(asked.answers), None)
        right = right_passages(asked, library.texts, places) if asked.answers else set()
        rows.append(
            {
                **{"number": number, "kind": asked.kind, "best": result.best},
                "outcome": judge(result.best, result.confidence, expected, Settings().answer_above),
                "read": bool(right & set(result.lists.get("final", []))),
                "ms": round(sum(result.timings_ms.values())),
            }
        )
    return rows


def report(half: str, ways: tuple[str, ...]) -> None:
    for name in ("choose", "mlqa"):
        runs = {way: _load(name, way) for way in {"before", "now", *ways}}
        numbers = sorted(runs["now"])
        random.Random(7).shuffle(numbers)
        middle = len(numbers) // 2
        numbers = numbers[:middle] if half == "A" else numbers[middle:]
        kinds = sorted({runs["now"][n]["kind"] for n in numbers})
        for way in WAYS:
            if not runs.get(way):
                continue
            run, now = runs[way], runs["now"]
            ends = Counter(run[n]["outcome"] for n in numbers)
            better, worse = (
                sum(a[n]["outcome"] == "right" != b[n]["outcome"] for n in numbers)
                for a, b in ((run, now), (now, run))
            )
            answers = ends["right"] + ends["wrong"]
            print(
                f"{name} {half} {way:8} {dict(sorted(ends.items()))}"
                f" | wrong {ends['wrong'] / max(1, answers):.0%} of answers"
                f" | right one read {sum(run[n]['read'] for n in numbers)}"
                f" | {sum(run[n]['ms'] for n in numbers) / len(numbers) / 1000:.1f} s"
                f" | right, against now: +{better} -{worse}, p = {chance(better, worse):.3f}"
            )
            for kind in kinds:
                some = Counter(run[n]["outcome"] for n in numbers if run[n]["kind"] == kind)
                print(f"    {kind}: {dict(sorted(some.items()))}")


def _load(name: str, way: str) -> dict[int, dict]:
    files = SAVED.glob(f"{name}-{way}-*.json")
    return {row["number"]: row for file in files for row in json.loads(file.read_text("utf-8"))}


if __name__ == "__main__":
    first, second, *rest = sys.argv[1:]
    if first == "report":
        report(second, tuple(rest) or WAYS)
    else:
        part, parts = map(int, rest or (1, 1))
        rows = measure(first, second, part, parts)
        SAVED.mkdir(parents=True, exist_ok=True)
        text = json.dumps(rows, ensure_ascii=False)
        (SAVED / f"{first}-{second}-{part}of{parts}.json").write_text(text, "utf-8")
