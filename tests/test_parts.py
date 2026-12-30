import numpy as np
import pytest

from praman.documents import WORDS, split
from praman.models import best_span
from praman.search.fuse import fuse
from praman.search.words import WordIndex, tokens


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Größe NAÏVE", ["grösse", "naïve"]),
        ("नियम क्या है", ["नियम", "क्या", "है"]),  # \w+ breaks these at the vowel signs
        ("عدد أيام الإجازة؟", ["عدد", "أيام", "الإجازة"]),
        ("東京都 2024年", ["東京", "京都", "2024", "年"]),
    ],
)
def test_words_are_found_in_any_script(text, expected):
    assert tokens(text) == expected


def test_a_stray_number_is_not_a_shared_word():
    words = WordIndex(["The tower opened in 2002"])
    assert not words.can_match("2002 में क्या खुला?")
    assert words.can_match("tower") and words.can_match("2002")
    assert words.search("??", 5) == []


def test_fusion_rewards_agreement():
    assert fuse([1, 2, 3], [3, 4, 1])[:2] == [1, 3]


@pytest.mark.parametrize(
    ("text", "most"),
    [("word " * 250, WORDS * 5), ("東" * 500, WORDS * 2), ("x" * 9000, WORDS * 40)],
)
def test_a_sentence_too_long_for_the_models_is_cut(text, most):
    assert all(len(passage) <= most for passage in split(text))


def test_passages_are_unbroken_pieces_of_the_text():
    text = "A title\n\n" + " ".join(f"Sentence number {i} is here." for i in range(60))
    passages = split(text)
    assert len(passages) > 1
    assert "\n".join(passages).split() == text.split()


def test_chinese_line_breaks_do_not_split_words():
    assert split("東京タ\nワー。完成した。") == ["東京タワー。完成した。"]


def test_a_span_never_leaves_the_passage_or_runs_backwards():
    starts, ends = np.array([1.0, 9.0, 0.0, 5.0]), np.array([1.0, 9.0, 6.0, 4.0])
    offsets = [(0, 0), (0, 4), (0, 5), (6, 9)]
    span = best_span(starts, ends, offsets, [None, 0, 1, 1])
    assert (span.start, span.end, span.score) == (6, 9, 9.0 - 2.0)
