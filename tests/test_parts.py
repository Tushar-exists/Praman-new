import numpy as np
import pytest

from praman.confidence import chance, leads
from praman.documents import TAIL, WORDS, split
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
    [
        ("word " * 250, (WORDS + TAIL) * 5),
        ("東" * 500, (WORDS + TAIL) * 2),
        ("x" * 9000, (WORDS + TAIL) * 40),
    ],
)
def test_a_sentence_too_long_for_the_models_is_cut(text, most):
    assert all(len(passage) <= most for passage in split(text))


def test_passages_are_unbroken_pieces_of_the_text():
    text = "A title\n\n" + " ".join(f"Sentence number {i} is here." for i in range(60))
    passages = split(text)
    assert len(passages) > 1
    assert "\n".join(passages).split() == text.split()


RULES = """# Expenses

## Meals

The daily meal allowance is 46 euros.

## Lost receipts

If you lost a receipt, fill in form F-12. This is accepted for amounts up to 50 euros.
"""


def test_a_section_keeps_its_heading_and_never_mixes_with_the_next():
    assert split(RULES) == [
        "Expenses\nMeals\nThe daily meal allowance is 46 euros.",
        "Lost receipts\nIf you lost a receipt, fill in form F-12. "
        "This is accepted for amounts up to 50 euros.",
    ]


def test_a_heading_without_markdown_is_found_and_a_list_is_not():
    text = "Opening hours\n\nWe open at 9.\n\n- bring a card\n\nParking\n\nBehind the house."
    assert split(text) == [
        "Opening hours\nWe open at 9.\nbring a card",
        "Parking\nBehind the house.",
    ]


def test_a_short_end_stays_with_the_rule_before_it():
    rule = "word " * (WORDS - 1) + "end. This holds up to 50 euros."
    assert split(rule) == [rule]


def test_a_rival_in_another_passage_lowers_the_chance():
    alone, contested = leads(["1958"], [5.0])[0], leads(["1958", "1960"], [5.0, 4.0])[0]
    assert contested == 1.0 < alone
    assert leads(["in 1958", "1958"], [5.0, 4.0])[0] == alone  # the same answer is no rival
    assert 0 < chance(5.0, contested, 2.0) < chance(5.0, alone, 2.0) < 1
    assert chance(5.0, alone, 0.0) < chance(5.0, alone, 2.0)


def test_chinese_line_breaks_do_not_split_words():
    assert split("東京タ\nワー。完成した。") == ["東京タワー。完成した。"]


def test_a_span_never_leaves_the_passage_or_runs_backwards():
    starts, ends = np.array([1.0, 9.0, 0.0, 5.0]), np.array([1.0, 9.0, 6.0, 4.0])
    offsets = [(0, 0), (0, 4), (0, 5), (6, 9)]
    span = best_span(starts, ends, offsets, [None, 0, 1, 1])
    assert (span.start, span.end, span.score) == (6, 9, 9.0 - 2.0)
