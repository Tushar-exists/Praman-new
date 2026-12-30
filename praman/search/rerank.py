"""Reranking: a slower model reads the question and a passage together, and scores the pair."""


def rerank(question: str, positions: list[int], texts: list[str], model) -> list[tuple[int, float]]:
    """(position, score) pairs, best first. `texts` holds every passage of the key."""
    if not positions:
        return []
    scores = model.scores(question, [texts[i] for i in positions])
    return sorted(zip(positions, scores, strict=True), key=lambda pair: -pair[1])
