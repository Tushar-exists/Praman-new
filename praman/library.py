from dataclasses import dataclass

import numpy as np

from .search.graph import Graph
from .search.outline import Outline
from .search.words import WordIndex


@dataclass(frozen=True)
class Library:
    """The documents of one key, ready to search. A passage is known by its position."""

    documents: list[str]  # the name of each passage's document
    texts: list[str]
    vectors: np.ndarray | None  # None when a file was embedded by a different model
    words: WordIndex
    graph: Graph
    outline: Outline
