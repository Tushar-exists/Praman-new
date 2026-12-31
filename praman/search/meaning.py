"""Meaning search: a model turns text into a vector, and similar meanings get close vectors."""

import numpy as np


def nearest(vectors: np.ndarray, question: np.ndarray, k: int) -> list[int]:
    """Passage positions, closest first. The vectors have length 1, so the dot product is the
    cosine. Every vector is compared: exact, and fast enough far beyond the size of one key."""
    if not len(vectors):
        return []
    scores = vectors @ question
    return [int(i) for i in np.argsort(-scores, kind="stable")[:k]]
