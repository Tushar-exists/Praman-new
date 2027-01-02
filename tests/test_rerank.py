"""Reranking and the second look: a fixed order, and a clear error when the model fails."""

import pytest

from praman.problem import Problem
from praman.search.rerank import rerank
from praman.search.second_look import is_weak, look_again

from .test_switches import key  # noqa: F401  (a key with 41 passages)


class Scores:
    """A reranker that gives each text the number that it consists of."""

    def scores(self, question, texts):
        return [float(text) for text in texts]


TEXTS = ["1", "3", "2", "3", "9", "3"]


def test_the_best_comes_first_and_ties_keep_the_order_of_the_search():
    assert rerank("?", [3, 0, 1, 2], TEXTS, Scores()) == [(3, 3.0), (1, 3.0), (2, 2.0), (0, 1.0)]
    assert rerank("?", [], TEXTS, Scores()) == []


def test_a_second_look_compares_only_what_comes_next():
    first = [(1, 3.0), (0, 1.0)]
    assert look_again("?", [0, 1, 5, 4, 2], first, 2, TEXTS, Scores()) == [
        (4, 9.0),
        (1, 3.0),
        (5, 3.0),
        (0, 1.0),
    ]


def test_nothing_found_is_weak_and_the_limit_itself_is_not():
    assert is_weak([], 0.65) and is_weak([(0, 0.64)], 0.65) and not is_weak([(0, 0.65)], 0.65)


@pytest.mark.parametrize("broken", ["nan", "inf", "-inf"])
def test_a_score_that_is_no_number_stops_the_question(broken):
    with pytest.raises(Problem):
        rerank("?", [0, 1], ["1", broken], Scores())
    with pytest.raises(Problem):
        look_again("?", [0, 1], [(0, 0.1)], 1, ["1", broken], Scores())


def test_a_broken_reranker_gives_a_clear_error_and_no_answer(client, key, monkeypatch, models):  # noqa: F811
    monkeypatch.setattr(models.reranker, "scores", lambda _, texts: [float("nan")] * len(texts))
    asked = {"question": "When was Tokyo Tower finished?"}
    reply = client.post("/v1/ask", json=asked, headers=key)
    assert reply.status_code == 500
    assert reply.json() == {
        "detail": "Reranking failed on this question. Ask in other words, or turn it off."
    }
