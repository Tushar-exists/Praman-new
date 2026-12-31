"""Second look: when the best passage still scores badly, compare more before giving up."""

from .rerank import rerank


def is_weak(scored: list[tuple[int, float]], weak_below: float) -> bool:
    return not scored or scored[0][1] < weak_below


def look_again(question, ranking, scored, further, texts, model) -> list[tuple[int, float]]:
    """Scores the `further` passages after those of the first try, then joins both lists."""
    rest = ranking[len(scored) : len(scored) + further]
    return sorted(scored + rerank(question, rest, texts, model), key=lambda pair: -pair[1])
