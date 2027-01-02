"""Outline search: finds the right section by its headings as well as its text.

A section is as close to the question as its closest passage, plus half of how close its path of
headings is, such as "Leave > Parental leave". Inspired by STAIR (arXiv 2609.03874), which is
something else: it trains a language model on the table of contents of one book. This needs no
training, so it works for a file that was added a moment ago. An experiment: see docs/RESULTS.md."""

from collections import defaultdict

import numpy as np

HEADINGS = 0.5  # what the path counts, next to 1 for the closest passage. See evals/outline.py
MOST = 3  # passages of one section, so that a long section doesn't fill the list


class Outline:
    def __init__(self, section_of: list[int | None], titles: dict[int, np.ndarray]):
        """`section_of` holds the section of each passage position, and None for a passage without
        a heading. `titles` holds the vector of each section's path."""
        self.sections = defaultdict(list)
        for position, section in enumerate(section_of):
            if section is not None:
                self.sections[section].append(position)
        self._titles = titles
        self._alone = [i for i, section in enumerate(section_of) if section is None]

    def __bool__(self) -> bool:
        return bool(self.sections)

    def search(self, vectors: np.ndarray, question: np.ndarray, k: int) -> list[int]:
        """Passage positions: the best ones of the best section, then those of the next. A passage
        without a heading is a section by itself, and its text speaks for both."""
        close = vectors @ question
        found = [(close[i] * (1 + HEADINGS), [i]) for i in self._alone]
        for section, passages in self.sections.items():
            best = sorted(passages, key=lambda i: -close[i])[:MOST]
            found.append((close[best[0]] + HEADINGS * (self._titles[section] @ question), best))
        found.sort(key=lambda one: -one[0])
        return [i for _, passages in found for i in passages][:k]
