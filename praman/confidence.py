"""How likely an answer is right, as a chance from 0 to 1.

The reader alone is too sure of itself: it finds a date for almost every "when", in any passage.
Two more signs show when that happens. Logistic regression weighs the three. The weights come from
evals/train_confidence.py, which learns them on public questions that are used for nothing else."""

import math
from collections.abc import Sequence

from .search.words import same

NOBODY = -12.0  # the score of a rival that isn't there: as low as the reader goes

#           base, reader, lead, rerank
RERANKED = (-1.374, 0.075, 0.123, 0.136)
NOT_RERANKED = (-1.721, 0.139, 0.12, 0.0)


def chance(
    reader: float, lead: float, rerank: float | None, weights: Sequence[float] = ()
) -> float:
    """`reader`: how much likelier these words are than "no answer here".
    `lead`: how far that is above the best different answer, read in another passage.
    `rerank`: how well the reranker thinks that the passage fits the question."""
    base, *each = weights or (NOT_RERANKED if rerank is None else RERANKED)
    signs = (reader, lead, rerank or 0.0)
    return 1 / (1 + math.exp(-base - sum(w * s for w, s in zip(each, signs, strict=True))))


def leads(answers: list[str], scores: list[float]) -> list[float]:
    """For each answer, its score minus that of its strongest rival. The same answer in another
    passage is no rival."""
    found = list(zip(answers, scores, strict=True))
    return [
        score - max([NOBODY, *(other for rival, other in found if not same(rival, answer))])
        for answer, score in found
    ]
