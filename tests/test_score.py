from praman.data import Passage
from praman.index import Index
from praman.score import Item, best_threshold, could_be, outcome, run, same, strictest, turned
from praman.writer import TestQuestion as Question
from praman.writer import checked_answer, checked_question

from .fakes import FakeEmbedder, make_praman

PASSAGE = Passage("a", "Leave", "Staff get 18 days of paid leave. Six days carry over.")


def item(expected, answer, confidence=5.0):
    return Item("?", expected, answer, confidence, None, True)


def test_right_means_mostly_the_same_words_and_the_same_numbers():
    assert same("18 days", "18 days")
    assert same("about 18 days of leave", "18 days")
    assert same("0.8", "Threshold 0.8")
    assert not same("20 days", "18 days")
    assert not same("18 days", "a few days")
    assert not same("Staff get 18 days of paid leave and six more carry over", "18 days")


def test_refusing_is_right_only_when_there_is_no_answer():
    assert outcome(item(None, "guess", 1.0), 3.0) == "refused"
    assert outcome(item(None, "guess", 5.0), 3.0) == "wrong"
    assert outcome(item("18 days", "18 days", 1.0), 3.0) == "missed"
    assert outcome(item("18 days", "six"), 3.0) == "wrong"


def test_the_threshold_separates_right_answers_from_guesses():
    items = [item("x", "x", 8.0), item("y", "y", 7.0), item(None, "guess", 2.0)]
    assert 2.0 < best_threshold(items) <= 7.0


def test_a_run_scores_only_questions_it_did_not_tune_on():
    praman = make_praman()
    tests = [Question(f"When did metro line {n} open?", "2002") for n in range(8)]
    report = run(praman, praman.index, tests)
    held = [i for i in report["items"] if i["held_out"]]
    assert sum(report["score"].values()) == len(held) == report["questions"] // 2
    assert {m["method"] for m in report["methods"]} >= {"words", "meaning", "second-look"}


def test_written_questions_must_have_their_answer_in_the_passage():
    def made(question, answer):
        return checked_question(f'{{"question": "{question}", "answer": "{answer}"}}', PASSAGE)

    assert made("How much paid leave do staff get?", "18 days").answer == "18 days"
    assert made("How much paid leave do staff get?", "20 days") is None
    assert made("Do staff really get 18 days?", "18 days") is None
    assert checked_question("I can't do that", PASSAGE) is None


def test_an_answer_without_a_real_citation_is_refused():
    assert checked_answer("Staff get 18 days [1].", 3)
    assert checked_answer("Staff get 18 days.", 3) is None
    assert checked_answer("Staff get 18 days [7].", 3) is None
    assert checked_answer("NOT FOUND", 3) is None


def test_an_index_can_grow_and_shrink():
    index = Index.empty().with_passages([PASSAGE], FakeEmbedder())
    grown = index.with_passages([Passage("b", "Travel", "Book the metro.")], FakeEmbedder())
    assert len(grown.passages) == len(grown.vectors) == 2
    assert [p.title for p in grown.without("Leave").passages] == ["Travel"]
    assert grown.without("Leave").without("Travel").by_words("metro", 5) == []


def test_a_perfect_small_test_still_leaves_doubt():
    assert round(could_be(0, 29), 2) == 0.10
    assert round(could_be(0, 59), 2) == 0.05
    assert could_be(1, 29) > could_be(0, 29)
    assert could_be(0, 0) == 1.0


def test_the_dial_keeps_the_most_answers_that_stay_within_the_limit():
    items = [item("x", "x", c) for c in (9.0, 8.0, 7.0, 6.0)]
    items += [item(None, "guess", 5.0), item("x", "x", 4.0), item(None, "guess", 3.0)]
    assert strictest(items, 0.05) == 6.0
    assert strictest(items, 0.2) == 4.0


def test_turning_the_dial_changes_the_score_but_not_the_answers():
    praman = make_praman()
    tests = [Question(f"When did metro line {n} open?", "2002") for n in range(8)]
    report = run(praman, praman.index, tests)
    strict = turned(report, 0.05)
    assert strict["allowed"] == 0.05 and not strict["proved"] and strict["needed"] == 59
    assert [i["answer"] for i in strict["items"]] == [i["answer"] for i in report["items"]]
    assert all(i["text"] for i in report["items"] if i["answer"])
