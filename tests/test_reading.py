"""Reading the answer out of a passage, and the chance that it is right."""

import math
import random
from types import SimpleNamespace

import numpy as np
import pytest

from praman.confidence import NOBODY, chance, leads
from praman.models import Span, best_span
from praman.pipeline import Result, Source, _read
from praman.settings import Settings

NAN, INF = float("nan"), float("inf")
PASSAGES = [
    "Tokyo Tower was finished in 1958.",
    "",
    " \n ",
    "टावर 1958 में बना।",
    "塔👩‍👩‍👧 1958年。",
    ".",
]


def read(texts, spans, fit=5.0, **settings) -> Result:
    """What the product makes of these spans. A reader can return anything."""
    models = SimpleNamespace(reader=SimpleNamespace(read=lambda question, texts: spans))
    result = Result(sources=[Source("a.md", text, {"meaning": 1}) for text in texts])
    result.lists["meaning"] = list(range(len(texts)))
    chosen = SimpleNamespace(**Settings().model_dump() | settings)
    _read("When?", [fit] * len(texts), chosen, models, result)
    return result


@pytest.mark.parametrize("signs", [1, 2])
def test_an_answer_is_always_an_exact_piece_of_its_passage(signs):
    luck, given = random.Random(1), 0
    numbers = [NAN, INF, -INF, -1e9, 1e9, -9.0, 0.0, 9.0, 30.0]
    for _ in range(3000):
        texts = luck.choices(PASSAGES, k=3)
        spans = [
            Span(
                *(luck.randint(-3, 40), luck.randint(-3, 40)),
                *(luck.choice(numbers), luck.choice(numbers)),
            )
            for _ in texts
        ]
        result = read(texts, spans, luck.choice(numbers), signs=signs)
        assert (
            result.confidence is not None and 0 <= result.confidence <= 1
        )  # which is never true for "not a number"
        if result.answer is None:
            assert result.reason == "no_proof" and result.proof is None
            continue
        given += 1
        proof = result.proof
        assert proof is not None
        source = texts[proof["source"] - 1]
        assert result.answer.strip() and proof["before"] + result.answer + proof["after"] == source
    assert given > 100


@pytest.mark.parametrize("bad", [NAN, INF, -INF])
def test_broken_numbers_from_the_model_are_no_answer(bad):
    offsets, ids = [(0, 0), (0, 5), (6, 9)], [None, 1, 1]
    broken, fine = np.full(3, bad), np.array([0.0, 2.0, 1.0])
    assert best_span(broken, broken, offsets, ids) == Span(0, 0, NOBODY)
    assert best_span(np.array([bad, 2.0, 1.0]), fine, offsets, ids) == Span(0, 0, NOBODY)
    one_is_fine = best_span(np.array([0.0, bad, 1.0]), fine, offsets, ids)
    assert (one_is_fine.start, one_is_fine.end, one_is_fine.score) == (6, 9, 2.0)
    assert chance(5.0, bad, 5.0) == chance(5.0, 5.0, bad, 0.0) == 0.0


def test_a_passage_without_words_has_no_answer():
    zeros = np.zeros(2)
    assert best_span(zeros, zeros, [(0, 0), (0, 4)], [None, 0]) == Span(0, 0, NOBODY)


def test_the_rival_stands_fully_before_or_after_the_answer():
    starts, ends = np.array([0.0, 6.0, 5.0, 3.0]), np.array([0.0, 1.0, 6.0, 4.0])
    span = best_span(starts, ends, [(0, 0), (0, 1), (2, 3), (4, 5)], [None, 1, 1, 1])
    assert (span.start, span.end, span.score) == (0, 3, 12.0)
    assert span.rival == 7.0  # the last word. "1 to 3" scores more, but shares words


def test_a_rival_in_the_same_passage_lowers_the_lead():
    assert leads(["1958"], [5.0], [4.0]) == [1.0]
    assert leads(["1958", "1960"], [5.0, 4.5], [4.0, 0.0]) == [0.5, -0.5]


def test_a_low_place_in_the_meaning_search_lowers_the_chance():
    first, tenth, last = (chance(5.0, 5.0, 2.0, math.log(place)) for place in (1, 10, 101))
    assert 1 > first > tenth > last > 0


def test_only_new_versions_use_the_new_signs():
    span = Span(28, 32, 9.0, rival=8.0)
    before, now = (read(PASSAGES[:1], [span], signs=signs) for signs in (1, 2))
    assert before.signs == [("1958", 9.0, 21.0, 5.0)]
    assert now.signs == [("1958", 9.0, 1.0, 5.0, 0.0)]
    assert before.confidence == round(chance(9.0, 21.0, 5.0), 3)
    assert now.confidence == round(chance(9.0, 1.0, 5.0, 0.0), 3)


def test_without_reranking_the_old_signs_are_used():
    span = [Span(28, 32, 9.0, rival=8.0)]
    assert len(read(PASSAGES[:1], span, signs=2, rerank=False).signs[0]) == 4
