from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from praman.confidence import chance, leads
from praman.documents import TAIL, WORDS, split
from praman.models import best_span
from praman.search.fuse import K_TRUSTED, fuse, trusted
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


def test_equally_good_passages_keep_the_order_of_the_documents():
    """The order of two equal passages used to depend on how many others there were."""
    for others in (0, 7, 300):
        words = WordIndex(["a red door", *["something else"] * others, *["a red door"] * 150])
        alike = [0, *range(others + 1, others + 150)]
        assert words.search("red", 20) == alike[:20]
        assert words.search("red", 100) == alike[:100]


@pytest.mark.parametrize(
    "question",
    ["", " \n\t", "?!…", "😀" * 500, "\0", "\ud800", "\u200c", "e" + "\u0301" * 499, "%s {} ' --"],
)
def test_a_strange_question_finds_nothing_and_breaks_nothing(question):
    for texts in ([], [""], ["?!"], ["The tower opened in 2002", ""]):
        words = WordIndex(texts)
        assert not words.can_match(question)
        assert words.search(question, 5) == []


def test_many_questions_at_once_find_what_each_finds_alone():
    words = WordIndex([f"word{i} word{i % 7} word{i % 50}" for i in range(500)])
    questions = [f"word{i % 7} word{i % 50}" for i in range(200)]
    alone = [words.search(question, 20) for question in questions]
    with ThreadPoolExecutor(8) as threads:
        assert list(threads.map(lambda question: words.search(question, 20), questions)) == alone


def test_fusion_rewards_agreement():
    assert fuse([1, 2, 3], [3, 4, 1])[:2] == [1, 3]


def test_fusion_without_trust_is_as_it_always_was():
    """Saved versions use it, so its order must never change, not even between equal scores."""
    assert fuse([7, 8, 9], [9, 5, 7, 6]) == [7, 9, 8, 5, 6]
    assert fuse([1, 2], [2, 1]) == fuse([1, 2], [2, 1]) == [1, 2]
    assert fuse([1, 2], [3, 4]) == [1, 3, 2, 4]


def test_fusion_joins_any_number_of_lists():
    assert fuse() == fuse([], []) == fuse({}, [], k=K_TRUSTED) == []
    assert fuse([5, 3, 4], []) == fuse([], [5, 3, 4]) == [5, 3, 4]
    assert fuse({1: 0.2, 2: 1.0}, [3, 2], [2, 4], [4, 3], k=K_TRUSTED)[0] == 2


def test_a_shared_common_word_does_not_push_down_what_meaning_found():
    meaning, size = list(range(100)), 1000
    found = [500, 501, 502]
    common = [*found, *range(600, 900)]  # a word like "the", in 303 of the 1000 passages
    joined = fuse(trusted(found, [common], size), meaning, k=K_TRUSTED)
    assert joined[:20] == meaning[:20]
    assert fuse(found, meaning)[:2] == [500, 0]  # without trust, the accident came first


def test_a_rare_name_is_still_found_when_meaning_misses_it():
    found = [500, 501]
    holders = [[500], [500, 501, *range(600, 900)]]  # the name stands in one passage only
    trust = trusted(found, holders, 1000)
    assert trust[500] > 0.8 and trust[501] < 0.3
    joined = fuse(trust, list(range(100)), k=K_TRUSTED)
    assert joined.index(500) < 5 and joined.index(501) > 20


def test_trust_is_between_0_and_1_in_any_library():
    assert trusted([], [], 0) == {} and trusted([0], [], 1) == {0: 0.0}
    for size in (1, 2, 10_000):
        for holding in {1, size}:
            trust = trusted([0], [range(holding)], size)
            assert 0 < trust[0] < 1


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
