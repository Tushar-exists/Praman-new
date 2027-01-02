"""Reranking: a slower model reads the question and a passage together, and scores the pair."""

from math import isfinite

from ..problem import Problem

BROKEN = "Reranking failed on this question. Ask in other words, or turn it off."


def rerank(question: str, positions: list[int], texts: list[str], model) -> list[tuple[int, float]]:
    """(position, score) pairs, best first. `texts` holds every passage of the key."""
    if not positions:
        return []
    scores = model.scores(question, [texts[i] for i in positions])
    # "Not a number" is neither smaller nor bigger than anything. Sorting would give any order, and
    # no later check would stop a wrong answer. So no answer is better.
    if not all(map(isfinite, scores)):
        raise Problem(500, BROKEN)
    return sorted(zip(positions, scores, strict=True), key=lambda pair: -pair[1])
