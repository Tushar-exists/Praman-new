"""Finds out how often Praman is right on someone's own documents, and which method suits them."""

import math
import random
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace

import numpy as np

from .index import Index
from .pipeline import METHODS, Praman, Settings
from .writer import TestQuestion

# Nothing in a company's documents should answer these. A good system refuses them.
OUTSIDE = [
    "Who painted the ceiling of the Sistine Chapel?",
    "What is the boiling point of nitrogen?",
    "Which river flows through Baghdad?",
    "Who won the 1983 cricket World Cup?",
    "How many bones does an adult human have?",
    "What is the capital of Mongolia?",
    "Who wrote the novel Godaan?",
    "What year did the Berlin Wall fall?",
]
ALWAYS = -1e9
OUTCOMES = ("right", "refused", "missed", "wrong")
ALLOWED = (0.05, 0.1, 0.2)  # shares of wrong answers that the dial offers
SURE = 0.95


@dataclass
class Item:
    question: str
    expected: str | None
    answer: str | None
    confidence: float
    source: str | None
    held_out: bool  # True when nothing was chosen or tuned using this question
    outcome: str = ""
    text: str = ""  # the passage it read the answer from
    quote: tuple[int, int] | None = None  # where the answer sits in that passage


class Remembered:
    """The methods share most of their work, so each pair is compared and read only once."""

    def __init__(self, reranker, reader):
        self.reranker, self.reader = reranker, reader
        self.known_scores, self.known_spans = {}, {}

    def scores(self, question: str, texts: list[str]) -> list[float]:
        return self._ask(self.known_scores, self.reranker.scores, question, texts)

    def read(self, question: str, texts: list[str]) -> list:
        return self._ask(self.known_spans, self.reader.read, question, texts)

    @staticmethod
    def _ask(known: dict, model, question: str, texts: list[str]) -> list:
        new = [t for t in dict.fromkeys(texts) if (question, t) not in known]
        if new:
            known.update(zip(((question, t) for t in new), model(question, new), strict=True))
        return [known[question, t] for t in texts]


def words_of(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def same(answer: str, expected: str) -> bool:
    """Right when at least half of the words are shared, and every number is the same.

    Word overlap (F1 of 0.5) is the rule the public benchmark uses. The rule about numbers is
    stricter: "20 days" shares half its words with "18 days".
    """
    ours, theirs = words_of(answer), words_of(expected)
    numbers = [{w for w in words if any(c.isdigit() for c in w)} for words in (ours, theirs)]
    shared = sum(min(ours.count(w), theirs.count(w)) for w in set(theirs))
    return numbers[0] == numbers[1] and shared > 0 and 4 * shared >= len(ours) + len(theirs)


def outcome(item: Item, answer_above: float) -> str:
    answered = item.answer is not None and item.confidence >= answer_above
    if item.expected is None:
        return "wrong" if answered else "refused"
    if not answered:
        return "missed"
    return "right" if same(item.answer, item.expected) else "wrong"


def points(items: Iterable[Item], answer_above: float) -> float:
    """A wrong answer costs a point, a missed one costs nothing. Silence beats a false answer."""
    value = {"right": 1, "refused": 1, "missed": 0, "wrong": -1}
    return float(np.mean([value[outcome(item, answer_above)] for item in items]))


def best_threshold(items: list[Item]) -> float:
    options = np.arange(-6, 14, 0.5)
    values = [points(items, t) for t in options]
    # Several settings often tie on a small test. The middle one is the least fragile.
    best = [t for t, v in zip(options, values, strict=True) if v == max(values)]
    return float(best[len(best) // 2])


def could_be(wrong: int, answers: int) -> float:
    """The highest true share of wrong answers that this result is still consistent with.

    Exact binomial bound (Clopper-Pearson), one-sided. 0 wrong of 29 still allows about 10%.
    """
    if wrong >= answers:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(40):
        rate = (low + high) / 2
        chance = sum(
            math.comb(answers, k) * rate**k * (1 - rate) ** (answers - k) for k in range(wrong + 1)
        )
        low, high = (rate, high) if chance > 1 - SURE else (low, rate)
    return high


def strictest(items: list[Item], allowed: float) -> float:
    """The lowest threshold that kept wrong answers within `allowed` on the tuning half."""
    ranked = sorted((i for i in items if i.answer is not None), key=lambda i: -i.confidence)
    threshold, wrong = -ALWAYS, 0
    for place, item in enumerate(ranked, 1):
        wrong += outcome(item, ALWAYS) == "wrong"
        if wrong / place <= allowed:
            threshold = item.confidence
    return threshold


def setting(items: list[Item], allowed: float | None) -> dict:
    """One position of the dial. It is set on one half and measured on the other."""
    tune = [item for item in items if not item.held_out]
    threshold = best_threshold(tune) if allowed is None else strictest(tune, allowed)
    outcomes = [outcome(item, threshold) for item in items]
    found = [o for o, item in zip(outcomes, items, strict=True) if item.held_out]
    counts = {name: found.count(name) for name in OUTCOMES}
    answers = counts["right"] + counts["wrong"]
    at_most = could_be(counts["wrong"], answers)
    return {
        "allowed": allowed,
        "answer_above": threshold,
        "outcomes": outcomes,
        "score": counts,
        "at_most": round(at_most, 3),
        "proved": allowed is not None and at_most <= allowed,
        "needed": allowed and math.ceil(math.log(1 - SURE) / math.log(1 - allowed)),
    }


def turned(report: dict, allowed: float | None) -> dict:
    """The same report with the dial in another position."""
    chosen = dict(next(s for s in report["dial"] if s["allowed"] == allowed))
    outcomes = zip(report["items"], chosen.pop("outcomes"), strict=True)
    return {**report, **chosen, "items": [{**item, "outcome": o} for item, o in outcomes]}


def run(praman: Praman, index: Index, tests: list[TestQuestion], seed: int = 7) -> dict:
    """One half of the questions chooses the method and threshold. The other half is the score."""
    tests = tests + [TestQuestion(q, None) for q in OUTSIDE]
    random.Random(seed).shuffle(tests)
    tests.sort(key=lambda t: t.answer is None)  # so that both halves get both kinds
    shared = Remembered(praman.reranker, praman.reader)
    tester = Praman(index, praman.embedder, shared, shared)
    results = {}
    for method in METHODS:
        settings = Settings(method=method, answer_above=ALWAYS)
        results[method] = [
            examine(tester, test, settings, held_out=bool(n % 2)) for n, test in enumerate(tests)
        ]

    chosen, table = {}, []
    for method, rows in results.items():
        tune = [item for item, _ in rows if not item.held_out]
        held = [(item, place) for item, place in rows if item.held_out]
        threshold = best_threshold(tune)
        chosen[method] = (points(tune, threshold), threshold)
        places = [place for item, place in held if item.expected is not None]
        table.append(
            {
                "method": method,
                "label": METHODS[method],
                "first": share(p == 1 for p in places),
                "top5": share(p is not None and p <= 5 for p in places),
                "right": share(outcome(i, threshold) in ("right", "refused") for i, _ in held),
            }
        )
    # The first of the best wins a tie, because it is the simpler and faster one.
    method = max(chosen, key=lambda m: chosen[m][0])
    items = [item for item, _ in results[method]]
    report = {
        "method": method,
        "questions": len(items),
        "methods": table,
        "dial": [setting(items, allowed) for allowed in (None, *ALLOWED)],
        "items": [asdict(item) for item in items],
    }
    return turned(report, None)


def examine(praman: Praman, test: TestQuestion, settings: Settings, held_out: bool):
    result = praman.ask(test.question, settings=settings)
    place = None
    if test.answer is not None:
        for number, evidence in enumerate(result.evidence_in_order(), 1):
            known = test.passage is not None
            if evidence.passage.id == test.passage if known else holds(evidence, test.answer):
                place = number
                break
    read = result.evidence[0].passage if result.evidence else None
    item = Item(
        test.question,
        test.answer,
        result.answer,
        round(result.confidence, 2),
        read.title if read else None,
        held_out,
        text=read.text if read else "",
        quote=result.quote,
    )
    return item, place


def holds(evidence, answer: str) -> bool:
    return f" {' '.join(words_of(answer))} " in f" {' '.join(words_of(evidence.passage.text))} "


def share(values: Iterable[bool]) -> float:
    values = list(values)
    return round(sum(values) / len(values), 3) if values else 0.0


def settings_from(report: dict | None) -> Settings:
    if not report:
        return Settings()
    return replace(Settings(), method=report["method"], answer_above=report["answer_above"])
