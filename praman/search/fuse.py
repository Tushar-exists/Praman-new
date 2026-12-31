"""Reciprocal rank fusion: joins ranked lists whose scores can't be compared with each other."""

K = 60  # softens the lead of first place, so agreement between lists counts for more


def fuse(*rankings: list[int]) -> list[int]:
    """A passage scores 1 / (60 + its rank) in every list that holds it."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, passage in enumerate(ranking, 1):
            scores[passage] = scores.get(passage, 0) + 1 / (K + rank)
    return sorted(scores, key=lambda passage: scores[passage], reverse=True)
