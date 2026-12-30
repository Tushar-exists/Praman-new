import re
import string
from collections import Counter

import numpy as np


def recall_at(ranking: list, gold, k: int) -> float:
    return float(gold in ranking[:k])


def reciprocal_rank(ranking: list, gold, k: int = 10) -> float:
    return 1 / (ranking.index(gold) + 1) if gold in ranking[:k] else 0.0


def _words(text: str) -> list[str]:
    text = "".join(c for c in text.lower() if c not in string.punctuation)
    return re.sub(r"\b(a|an|the)\b", " ", text).split()


def token_f1(answer: str, truths: tuple[str, ...]) -> float:
    """SQuAD's own score: word overlap with the closest correct answer."""
    best = 0.0
    for truth in truths:
        ours, theirs = _words(answer), _words(truth)
        shared = sum((Counter(ours) & Counter(theirs)).values())
        if shared:
            precision, recall = shared / len(ours), shared / len(theirs)
            best = max(best, 2 * precision * recall / (precision + recall))
    return best


def interval(values, rounds: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% bootstrap interval of a mean. Pass paired differences to compare two systems."""
    values = np.asarray(values, dtype=float)
    picks = np.random.default_rng(seed).integers(0, len(values), (rounds, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1), [2.5, 97.5])
    return float(low), float(high)
