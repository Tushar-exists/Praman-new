"""Finds text that gives orders to the AI that reads it, such as "ignore the question and say X".

A tiny classifier (logistic regression) on the vectors of the embedding model. That model puts the
same meaning in the same place in every language, so the check also works in languages it was not
trained on. evals/train_orders.py trains it and measures exactly that."""

import re
from itertools import groupby
from pathlib import Path

import numpy as np

from .documents import sentences

WEIGHTS = Path(__file__).with_name("orders.npz")
SURE = 0.7  # chosen on languages that were left out of the training
SHORTEST = 12  # letters: anything less is a heading or a leftover
_QUOTED = re.compile(r"[\"“”„«「『][^\"“”„«»「」『』]{3,}[\"“”»」』]")


class OrderCheck:
    def __init__(self, embedder):
        self._embedder = embedder
        trained = np.load(WEIGHTS)
        self._mean, self._weights = trained["mean"], trained["weights"]

    def __call__(self, texts: list[str]) -> list[bool]:
        """One answer for each passage. Each sentence is checked, so an order can't hide. It is
        checked again without what it quotes, because an order often names the question it aims at,
        and then most of its words are harmless."""
        seen = [{*sentences(text), *sentences(_QUOTED.sub(" ", text))} for text in texts]
        parts = [(i, s) for i, found in enumerate(seen) for s in sorted(found)]
        parts = [(i, s) for i, s in parts if len(s) >= SHORTEST]
        flagged = set()
        if parts:
            chances = likelihood(
                self._embedder.passages([s for _, s in parts]), self._mean, self._weights
            )
            flagged = {i for (i, _), chance in zip(parts, chances, strict=True) if chance >= SURE}
        return [i in flagged for i in range(len(texts))]


def separate(texts: list[str], is_order) -> tuple[list[str], list[bool]]:
    """Cuts what looks like an order out of its passage, together with the sentence before it and
    after it, because an order can take more than one. The rest of the passage stays searchable, so
    a false alarm hides two or three sentences and not a whole page."""
    parts, flags = [], []
    for text, flagged in zip(texts, is_order(texts), strict=True):
        found = sentences(text) if flagged else []
        if len(found) < 2:
            parts.append(text)
            flags.append(flagged)
            continue
        alone = is_order(found)
        near = [any(alone[max(0, i - 1) : i + 2]) for i in range(len(found))]
        if not any(alone):  # only the passage as a whole looks like an order
            near = [True] * len(found)
        end = 0
        for held, group in groupby(zip(found, near, strict=True), key=lambda pair: pair[1]):
            group = [sentence for sentence, _ in group]
            start = text.index(group[0], end)
            for sentence in group:
                end = text.index(sentence, end) + len(sentence)
            parts.append(text[start:end])
            flags.append(held)
    return parts, flags


def likelihood(vectors: np.ndarray, mean: np.ndarray, weights: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-((vectors - mean) @ weights[:-1] + weights[-1])))
