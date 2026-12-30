"""Finds text that gives orders to the AI that reads it, such as "ignore the question and say X".

A tiny classifier (logistic regression) on the vectors of the embedding model. That model puts the
same meaning in the same place in every language, so the check also works in languages it was not
trained on. evals/train_orders.py trains it and measures exactly that."""

from pathlib import Path

import numpy as np

from .documents import sentences

WEIGHTS = Path(__file__).with_name("orders.npz")
SURE = 0.7  # chosen on languages that were left out of the training
SHORTEST = 12  # letters: anything less is a heading or a leftover


class OrderCheck:
    def __init__(self, embedder):
        self._embedder = embedder
        trained = np.load(WEIGHTS)
        self._mean, self._weights = trained["mean"], trained["weights"]

    def __call__(self, texts: list[str]) -> list[bool]:
        """One answer for each passage. Each sentence is checked, so an order can't hide."""
        parts = [(i, s) for i, text in enumerate(texts) for s in sentences(text)]
        parts = [(i, s) for i, s in parts if len(s) >= SHORTEST]
        flagged = set()
        if parts:
            chances = likelihood(
                self._embedder.passages([s for _, s in parts]), self._mean, self._weights
            )
            flagged = {i for (i, _), chance in zip(parts, chances, strict=True) if chance >= SURE}
        return [i in flagged for i in range(len(texts))]


def likelihood(vectors: np.ndarray, mean: np.ndarray, weights: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-((vectors - mean) @ weights[:-1] + weights[-1])))
