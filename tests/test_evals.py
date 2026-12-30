import pytest

from evals.metrics import interval, recall_at, reciprocal_rank, token_f1
from evals.report import corrected, outcome, reranked
from praman.data import split_of

ROW = {
    "group": "en",
    "answers": ["in 2002"],
    "pool": [str(i) for i in range(30)],
    "rerank": [0.1] * 29 + [0.9],
    "reads": {"0": ["2002", 3.0], "29": ["1853", 1.0]},
}


def test_ranking_metrics():
    assert recall_at(["a", "b"], "b", 1) == 0
    assert recall_at(["a", "b"], "b", 2) == 1
    assert reciprocal_rank(["a", "b"], "b") == 0.5
    assert reciprocal_rank(["a"], "z") == 0


def test_token_f1_ignores_case_articles_and_punctuation():
    assert token_f1("The Delhi Metro.", ("delhi metro",)) == 1
    assert token_f1("Delhi", ("Delhi Metro",)) == pytest.approx(2 / 3)
    assert token_f1("tea", ("coffee",)) == 0


def test_interval_holds_the_mean():
    low, high = interval([0, 1] * 100)
    assert low < 0.5 < high


def test_wider_search_reaches_deeper_only_when_weak():
    assert "29" not in reranked(ROW, 20)
    assert corrected(ROW, weak_below=0.5)[0] == "29"
    assert "29" not in corrected(ROW, weak_below=0.0)


def test_refusing_is_right_only_when_there_is_no_answer():
    assert outcome(ROW, ["0"], threshold=0) == 1
    assert outcome(ROW, ["0"], threshold=9) == 0
    assert outcome({**ROW, "group": "none"}, ["0"], threshold=9) == 1


def test_an_article_is_never_in_both_splits():
    assert split_of("Super Bowl 50") == split_of("Super Bowl 50")
