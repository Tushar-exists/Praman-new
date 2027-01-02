"""How documents are cut: nothing may get lost, and nothing may be put together that wasn't."""

import random
import time

import pytest

from praman.documents import TAIL, WORDS, Unreadable, _size, split

# Everything that means something to `split`, and some strange signs. Random texts are made of it.
SIGNS = "# ## - * > ** *** ``` ~~~ | --- === |---|---| 1. 5 2**3 Dr. e.g. Word a $5 (500)"
SCRIPTS = "東京 。 ！ ” สวัส ำ ค่ะ नियम । ؟ هل . ? ! ... 😀 _ + • ) ]"
BITS = [*SIGNS.split(), *SCRIPTS.split()]
BITS += [" ", "\n", "\n\n", "\r", "\r\n", "\f", "\t", "\u00a0", "\u200b", "\u2028", ". ", "word "]
BITS += ["x" * 90, "東" * 30, "word " * 30, "| a | b |\n"]


def letters(text: str) -> str:
    return "".join(filter(str.isalnum, text))


def test_no_text_is_lost_between_passages():
    luck = random.Random(1)
    for _ in range(3000):
        bits = luck.choices(BITS, k=luck.choice([3, 10, 40]))
        # The numbers make every passage different, because repeated ones are kept only once.
        text = "".join(f"{bit}{i} " if letters(bit) else bit for i, bit in enumerate(bits))
        if letters(text):
            passages = split(text)
            assert letters("".join(passages)) == letters(text)
            assert all(_size(passage) <= WORDS + TAIL for passage in passages)


@pytest.mark.parametrize("text", ["---", "**", "# \n\n***\n"])
def test_a_file_of_only_signs_is_refused(text):
    with pytest.raises(Unreadable):
        split(text)


@pytest.mark.parametrize(
    "bit",
    [
        "word.\n\n",
        "# a\nb.\n\n",
        "- ",
        "|\n",
        "| a | b |\n",
        "```\n~~~\n",
        "a\n---\n",
        "\n ",
        "東 ",
    ],
)
def test_an_odd_file_takes_time_in_step_with_its_size(bit):
    def seconds(size: int) -> float:
        start = time.perf_counter()
        split("x. " + bit * (size // len(bit)))
        return time.perf_counter() - start

    assert seconds(400_000) < 12 * seconds(100_000) + 1  # 4 times the text: never 16 times the time


def test_rows_and_list_items_stay_whole_and_apart():
    rows = "\n".join(f"| Thing {i} | {i * 3} euros | {i} left in the store |" for i in range(40))
    passages = split(f"# Prices\n\n| Item | Price | Stock |\n|---|---|---|\n{rows}")
    assert passages[0].startswith("Prices\n| Item | Price | Stock |\n| Thing 0 | 0 euros |")
    assert all(line in rows for passage in passages[1:] for line in passage.split("\n"))
    assert split("- 東京\n- 大阪\n- long and\n  wrapped") == ["東京\n大阪\nlong and wrapped"]


def test_a_sign_that_can_be_a_minus_stays():
    assert split("Lowest:\n- 5 degrees\n- rain\n\n> 50 euros: ask first") == [
        "Lowest:\n- 5 degrees\nrain\n> 50 euros: ask first"
    ]
    assert split("**Bold** and 2**3 and 這是**重要**的") == ["Bold and 2**3 and 這是重要的"]


def test_code_is_kept_as_it_is():
    code = "```\n# install it\npip install x\n\n- run: **y\n```"
    assert split(f"Run this.\n\n{code}\n\n# Next\n\nWait.") == [
        "Run this.\n" + code.replace("\n\n", "\n"),
        "Next\nWait.",
    ]


def test_lines_of_signs_are_no_text_and_underlined_headings_are_headings():
    assert split("Title\n=====\n\nOne.\n\n---\n\nTwo.\n\nPart\n----\n\nThree.") == [
        "Title\nOne.\nTwo.",
        "Part\nThree.",
    ]


def test_a_heading_is_never_alone_when_its_text_is_long():
    assert split("# Terms\n\n" + "word " * WORDS + "end.")[0].startswith("Terms\nword word")


def test_a_passage_does_not_end_after_an_abbreviation_or_before_a_closing_mark():
    text = "word " * (WORDS - 20) + "end. He met Dr. " + "Smith " * 20 + "today. " + "word " * 60
    assert split(text)[0].endswith("end.")
    assert all(not passage.startswith("”") for passage in split("他说：“你好。”" * 60))


def test_thai_is_cut_at_a_space_and_never_before_a_vowel_sign():
    assert all(passage.endswith("สวัสดีครับ") for passage in split("สวัสดีครับ " * 80))
    assert all(passage[0] == "ก" for passage in split("กำกี" * 300))


@pytest.mark.parametrize("unit", ["1,234,567.89", "3f2a9c0b7d1e4f6a8b9c", "a[i]=b[i]*c[i];"])
def test_what_gives_the_models_many_tokens_counts_as_several_words(unit):
    passages = split(f"{unit} " * 400)
    assert max(map(len, passages)) < 3 * (WORDS + TAIL) * 1.5  # about 3 letters for each word
