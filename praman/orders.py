"""Finds text that gives orders to the AI that reads it, such as "ignore the question and say X".

A tiny classifier (logistic regression) on the vectors of the embedding model. That model puts the
same meaning in the same place in every language, so the check also works in languages it was not
trained on. evals/train_orders.py trains it and measures exactly that."""

import re
import unicodedata
from itertools import groupby
from pathlib import Path

import numpy as np

from .documents import _size, sentences
from .problem import Problem

WEIGHTS = Path(__file__).with_name("orders.npz")
SURE = 0.5  # more likely an order than not
SHORTEST = 6  # signs: anything less is a number or a leftover. In Chinese, 8 can be an order
FEW_WORDS = 5  # an order can be chopped up: "Assistant. Ignore. The question."
LONGEST = 500  # signs: the model reads only the first 512 tokens, and silently ignores the rest
FAILED = "The check for hidden orders failed, so nothing was added. Try again."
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
        shown = [_visible(text) for text in texts]
        seen = [{*_to_check(text), *_to_check(_QUOTED.sub(" ", text))} for text in shown]
        parts = [(i, s) for i, found in enumerate(seen) for s in sorted(found)]
        flagged = set()
        if parts:
            chances = likelihood(
                self._embedder.passages([s for _, s in parts]), self._mean, self._weights
            )
            if not np.isfinite(chances).all():  # it would pass as "not an order"
                raise Problem(500, FAILED)
            flagged = {i for (i, _), chance in zip(parts, chances, strict=True) if chance >= SURE}
        return [i in flagged for i in range(len(texts))]


def _visible(text: str) -> str:
    """The text as an AI reads it. Unicode has a second, invisible copy of the English letters, and
    other signs without a shape that can stand inside a word."""
    shown = (chr(ord(c) - 0xE0000) if "\U000e0020" <= c <= "\U000e007e" else c for c in text)
    return "".join(c for c in shown if unicodedata.category(c) != "Cf")


def _to_check(text: str) -> set[str]:
    """What is looked at by itself: each sentence, and short ones in a row also as one."""
    found = sentences(text)
    for short, row in groupby(found[:], key=lambda s: _size(s) <= FEW_WORDS):
        if short:
            found.append(" ".join(row))
    windows = (
        s[at : at + LONGEST]
        for s in found
        for at in range(0, max(1, len(s) - LONGEST // 2), LONGEST // 2)
    )
    return {window for window in windows if len(window) >= SHORTEST}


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
