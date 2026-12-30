"""Scores: what happened to each test question, and how sure a small test can be."""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .models import Models
from .pipeline import ask
from .search.words import holds, tokens
from .settings import Settings

OUTCOMES = ("right", "refused", "not_answered", "wrong")  # "refused" means rightly refused
POINTS = {"right": 1, "refused": 1, "not_answered": 0, "wrong": -1}
SURE = 0.95


@dataclass(frozen=True)
class Attempt:
    """One question tried once. `best` is the answer it had in mind, even if it stayed silent."""

    question_id: int
    question: str
    expected: str | None
    best: str | None
    score: float | None
    document: str | None
    outcome: str
    ms: float


def same(answer: str, expected: str) -> bool:
    """The answer holds the whole expected one, or they share at least half of their words, as in
    the public benchmark (an F1 of 0.5). Every number must be the same: "20 days" shares half its
    words with "18 days"."""
    ours, theirs = tokens(answer), tokens(expected)
    numbers = [{w for w in words if any(map(str.isdigit, w))} for words in (ours, theirs)]
    shared = sum(min(ours.count(w), theirs.count(w)) for w in set(theirs))
    alike = shared > 0 and 4 * shared >= len(ours) + len(theirs)
    return numbers[0] == numbers[1] and (alike or holds(answer, expected))


def judge(best: str | None, score: float | None, expected: str | None, answer_above: float) -> str:
    answered = best is not None and score >= answer_above
    if expected is None:
        return "wrong" if answered else "refused"
    if not answered:
        return "not_answered"
    return "right" if same(best, expected) else "wrong"


def try_question(row: dict, library, settings: Settings, models: Models) -> Attempt:
    result = ask(row["question"], library, settings, models)
    return Attempt(
        question_id=row["id"],
        question=row["question"],
        expected=row["answer"],
        best=result.best,
        score=result.reader_score,
        document=result.sources[result.best_source].document if result.best else None,
        outcome=judge(result.best, result.reader_score, row["answer"], settings.answer_above),
        ms=round(sum(result.timings_ms.values()), 1),
    )


def split(questions: list[dict]) -> tuple[list[dict], list[dict]]:
    """One half to choose with, one half to check with. A question that has chosen something stays
    on that side for good. Both halves get questions with an answer and without."""
    choose = [q for q in questions if q["used_to_choose"]]
    check = []
    for answerable in (True, False):
        sides = [[q for q in choose if (q["answer"] is not None) == answerable], []]
        for q in questions:
            if not q["used_to_choose"] and (q["answer"] is not None) == answerable:
                side = int(len(sides[0]) > len(sides[1]))
                sides[side].append(q)
                (choose, check)[side].append(q)
    return choose, check


def points(outcomes: Iterable[str]) -> float:
    """Right is +1, silence is 0, wrong is -1. So a wrong answer is worse than no answer."""
    values = [POINTS[outcome] for outcome in outcomes]
    return sum(values) / len(values)


# Suggested settings

NOTHING = {"words": False, "meaning": False, "rerank": False, "second_look": False}
COMBINATIONS = {  # from the simplest to the most thorough
    "Word search": {"words": True},
    "Meaning search": {"meaning": True},
    "Both searches": {"words": True, "meaning": True},
    "Both, reranked": {"words": True, "meaning": True, "rerank": True},
    "Both, reranked, second look": {
        **{"words": True, "meaning": True, "rerank": True, "second_look": True}
    },
}
WITH_GRAPH = {
    "Both and graph, reranked": {**{"words": True, "meaning": True, "graph": True, "rerank": True}},
}


def compare(questions, library, models: Models, step: Callable[[], None]) -> list[dict]:
    """Every combination on every question, best first. A tie goes to the faster one."""
    combinations = COMBINATIONS | (WITH_GRAPH if library.graph else {})
    results = []
    for name, switches in combinations.items():
        settings = Settings(**NOTHING | switches)
        attempts = []
        for question in questions:
            attempts.append(try_question(question, library, settings, models))
            step()
        outcomes = [attempt.outcome for attempt in attempts]
        results.append(
            {
                "name": name,
                "switches": settings.without_limit().model_dump(),
                "score": {outcome: outcomes.count(outcome) for outcome in OUTCOMES},
                "points": round(points(outcomes), 3),
                "ms": round(sum(attempt.ms for attempt in attempts) / len(attempts)),
            }
        )
    return sorted(results, key=lambda result: (-result["points"], result["ms"]))


# The limit on wrong answers


def highest_share(wrong: int, answers: int) -> float:
    """The highest true share of wrong answers that this result still fits, with 95% certainty.
    None wrong of 29 still fits 10%. (The exact binomial bound, also called Clopper-Pearson.)"""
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


def answers_needed(limit: int) -> int:
    """The fewest answers that can prove a limit, and then only with none of them wrong."""
    return math.ceil(math.log(1 - SURE) / math.log(1 - limit / 100))


def find_limit(limit: int, choose: list[dict], check: list[dict]) -> dict:
    """Sets the threshold on one half of a test run, and checks it on the other half. Both use the
    same strict rule: a threshold that only just fits one half would mostly fail on the other."""

    def wrong(row: dict) -> bool:
        return judge(row["best"], row["score"], row["expected"], -math.inf) == "wrong"

    threshold, mistakes = None, 0
    answers = sorted((r for r in choose if r["best"] is not None), key=lambda r: -r["score"])
    for place, row in enumerate(answers, 1):
        mistakes += wrong(row)
        tied = place < len(answers) and answers[place]["score"] == row["score"]
        if not tied and highest_share(mistakes, place) * 100 <= limit:
            threshold = row["score"]
    given = [r for r in check if r["best"] is not None and r["score"] >= (threshold or 0)]
    if threshold is None:
        given = []
    found = sum(map(wrong, given))
    at_most = highest_share(found, len(given))
    needed = answers_needed(limit)
    if at_most * 100 <= limit:
        problem = None
    elif len(given) < needed:
        problem = f"The check had {len(given)} answers. It takes {needed} to prove {limit}%."
    else:
        problem = f"{found} of {len(given)} answers were wrong. That could be over {limit}%."
    return {
        "limit": limit,
        "answer_above": threshold,
        "answers": len(given),
        "wrong": found,
        "at_most": round(at_most * 100, 1),
        "problem": problem,
    }
