"""Meaning search: a model turns text into a vector, and similar meanings get close vectors."""

import numpy as np


def nearest(vectors: np.ndarray, question: np.ndarray, k: int) -> list[int]:
    """Passage positions, closest first, and the earlier passage first when two are equal. The
    vectors have length 1, so the dot product is the cosine. Every vector is compared: exact, and
    a few milliseconds for 10,000 passages. A damaged vector (not a number) is never found."""
    if not len(vectors):
        return []
    # Not `@`: that may give two copies of one passage scores that differ in the last digit.
    scores = np.einsum("ij,j->i", vectors, question)
    usable = np.flatnonzero(np.isfinite(scores))
    return [int(i) for i in usable[np.argsort(-scores[usable], kind="stable")][:k]]
