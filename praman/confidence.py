"""How likely an answer is right, as a chance from 0 to 1.

The reader alone is too sure of itself: it finds a date for almost every "when", in any passage.
More signs show when that happens, and logistic regression weighs them. `format` in the settings of
a version says which: 1 is the first three, 2 adds the place in the meaning search. The weights come
from evals/train_confidence.py and evals/reader.py, which learn them on public questions."""

import math
from collections.abc import Sequence

from .search.words import same

NOBODY = -12.0  # the score of a rival that isn't there: as low as the reader goes

#           base, reader, lead, rerank
RERANKED = (-1.374, 0.075, 0.123, 0.136)
NOT_RERANKED = (-1.721, 0.139, 0.12, 0.0)
#         base, reader, lead, rerank, place
PLACED = (-0.751, 0.03, 0.144, 0.107, -0.569)


def chance(
    reader: float,
    lead: float,
    rerank: float | None,
    place: float | None = None,
    weights: Sequence[float] = (),
) -> float:
    """`reader`: how much likelier these words are than "no answer here".
    `lead`: how far that is above the best different answer: see leads().
    `rerank`: how well the reranker thinks that the passage fits the question.
    `place`: where the passage stood in the meaning search, as the logarithm of 1, 2, 3...
    A sign that is no number gives no chance at all, so Praman stays silent."""
    if place is None:
        base, *each = weights or (NOT_RERANKED if rerank is None else RERANKED)
        signs = (reader, lead, rerank or 0.0)
    else:
        base, *each = weights or PLACED
        signs = (reader, lead, rerank or 0.0, place)
    if not all(map(math.isfinite, signs)):
        return 0.0
    total = base + sum(w * s for w, s in zip(each, signs, strict=True))
    return 1 / (1 + math.exp(-max(total, -500.0)))  # math.exp fails above 709


def leads(answers: list[str], scores: list[float], inside: Sequence[float] = ()) -> list[float]:
    """For each answer, its score minus that of its strongest rival. The same answer in another
    passage is no rival. `inside`: the best other words of each answer's own passage."""
    found = list(zip(answers, scores, inside or [NOBODY] * len(answers), strict=True))
    return [
        score - max([NOBODY, own, *(other for rival, other, _ in found if not same(rival, answer))])
        for answer, score, own in found
    ]
