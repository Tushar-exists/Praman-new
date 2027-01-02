"""Reciprocal rank fusion: joins ranked lists whose scores can't be compared with each other.

Word search also finds passages that share only a common word with the question, most of all when
the question is in another language. So a place in its list can count for less than a full one."""

from collections.abc import Collection
from math import log

K = 60  # softens the lead of first place, so agreement between lists counts for more
K_TRUSTED = 20  # less soft, because a weaker list can no longer push good passages down as much


def fuse(*rankings: list[int] | dict[int, float], k: int = K) -> list[int]:
    """A passage scores 1 / (k + its rank) in every list that holds it. A list can also be a dict,
    still best first, that says how much to trust each passage in it, from 0 to 1. Equal scores
    stay in the order in which the lists name them, so the same lists always give the same order."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, passage in enumerate(ranking, 1):
            trust = ranking[passage] if isinstance(ranking, dict) else 1
            scores[passage] = scores.get(passage, 0) + trust / (k + rank)
    return sorted(scores, key=lambda passage: scores[passage], reverse=True)


def trusted(ranking: list[int], holders: list[Collection[int]], size: int) -> dict[int, float]:
    """How much to trust each passage of word search: as much as its rarest shared word is rare.
    `holders`: for each word of the question, the passages that hold it. `size`: all passages.
    A name that stands in one passage counts almost fully, a word like "the" almost nothing."""
    trust = dict.fromkeys(ranking, 0.0)
    for passages in holders:
        rare = log((size + 1) / (len(passages) + 0.5)) / log((size + 1) / 0.5)
        for passage in passages:
            if passage in trust:
                trust[passage] = max(trust[passage], rare)
    return trust
