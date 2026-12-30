"""Second look: when the best passage still scores badly, compare many more before giving up."""

from .rerank import rerank

WIDE = 100  # passages compared in total


def is_weak(scored: list[tuple[int, float]], weak_below: float) -> bool:
    return not scored or scored[0][1] < weak_below


def look_again(question, ranking, scored, texts, model) -> list[tuple[int, float]]:
    """Scores only the passages the first try didn't reach, then joins both lists."""
    seen = {position for position, _ in scored}
    rest = [p for p in ranking[:WIDE] if p not in seen]
    return sorted(scored + rerank(question, rest, texts, model), key=lambda pair: -pair[1])
