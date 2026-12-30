import numpy as np

from praman.index import Index
from praman.models import best_span
from praman.pipeline import fuse

from .fakes import PASSAGES, FakeEmbedder, make_praman


def test_answer_is_an_exact_quote():
    result = make_praman().ask("When did the Delhi Metro open?")
    start, end = result.quote
    assert result.answer == "2002" == result.evidence[0].passage.text[start:end]


def test_hindi_question_finds_an_english_passage():
    assert make_praman().ask("दिल्ली मेट्रो कब खुली?").evidence[0].passage.id == "a"


def test_hindi_skips_word_search(monkeypatch):
    praman = make_praman()
    monkeypatch.setattr(praman.index, "by_words", None)
    praman.ask("दिल्ली मेट्रो कब खुली?")


def test_refuses_without_proof():
    result = make_praman().ask("Who invented chai?")
    assert result.answer is None
    assert result.quote is None
    assert result.evidence


def test_the_reply_shows_where_each_search_placed_the_proof():
    result = make_praman().ask("When did the Delhi Metro open?")
    assert result.evidence[0].ranks == {"words": 1, "meaning": 1, "final": 1}
    assert result.evidence[0].position in result.candidates


def test_searches_wider_only_when_the_first_try_is_weak():
    praman = make_praman(candidates=1, weak_below=0.5)
    assert not praman.ask("Delhi Metro").corrected
    assert praman.ask("Who was Ashoka?").corrected
    assert praman.reranker.batches == [1, 1, 2]


def test_fusion_rewards_agreement():
    assert fuse([1, 2, 3], [3, 4, 1])[:2] == [1, 3]


def test_index_survives_a_round_trip(tmp_path):
    index = Index.build(PASSAGES, FakeEmbedder())
    index.save(tmp_path)
    loaded = Index.load(tmp_path)
    assert loaded.version == index.version
    assert loaded.by_words("mumbai trains", 1) == index.by_words("mumbai trains", 1) == [1]


def test_question_without_known_words_finds_nothing_by_words():
    assert Index.build(PASSAGES, FakeEmbedder()).by_words("??", 5) == []


def test_span_never_leaves_the_passage_or_runs_backwards():
    starts, ends = np.array([1.0, 9.0, 0.0, 5.0]), np.array([1.0, 9.0, 6.0, 4.0])
    offsets = [(0, 0), (0, 4), (0, 5), (6, 9)]
    span = best_span(starts, ends, offsets, [None, 0, 1, 1])
    assert (span.start, span.end) == (6, 9)
    assert span.confidence == 9.0 - 2.0
