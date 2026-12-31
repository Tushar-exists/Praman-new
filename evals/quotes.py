"""Does the quote checker let an altered quote pass, and does it accept the real ones?

    uv run python -m evals.quotes   # about a minute, without any model

The quotes are sentences from XQuAD, a public set with the same articles in 12 languages. Each one
is altered in ways that change what it says. Then the same sentences are only written differently,
as happens when somebody copies them: other quotation marks, line breaks, no full stop. An altered
quote that still stands in the text, word for word, is a real quote and is not counted."""

import random
import re
from concurrent.futures import ProcessPoolExecutor

from praman.documents import sentences
from praman.quotes import Text, Texts, words

from .development import LANGUAGES, XQUAD, _download

EACH = 40  # sentences from each language


def altered(sentence: str, other: str, luck: random.Random) -> dict[str, str]:
    """The sentence with one thing changed. `other` lends a word."""
    found, marks = {}, words(sentence)

    def put(i: int, text: str) -> str:
        return sentence[: marks[i].start] + text + sentence[marks[i].end :]

    numbers = [i for i, w in enumerate(marks) if re.fullmatch(r"\d{1,6}", w.spelled)]
    if numbers:
        i = luck.choice(numbers)
        found["another number"] = put(i, str(int(marks[i].spelled) + luck.randint(1, 9)))
        found["a digit more"] = put(i, f"1{marks[i].spelled}")
        found["a digit less"] = put(i, marks[i].spelled[1:] or "0")
        found["a minus added"] = put(i, f" - {marks[i].spelled}")
        found["written as a loss"] = put(i, f" ({marks[i].spelled}) ")
    middle = range(1, len(marks) - 1)
    found["a word left out"] = put(luck.choice(middle), " ")
    i, word = luck.choice(middle), luck.choice(words(other)).spelled
    if word.casefold() != marks[i].key:
        found["another word"] = put(i, word)
        found["a word added in brackets"] = put(i, f"{marks[i].spelled} [{word}] ")
    i = luck.choice(range(1, len(marks) - 2))
    a, b = marks[i], marks[i + 1]
    if a.key != b.key:
        between = sentence[a.end : b.start]
        found["two words swapped"] = put(i, b.spelled)[: a.start] + (
            f"{sentence[b.start : b.end]}{between}{sentence[a.start : a.end]}{sentence[b.end :]}"
        )
    return found


def rewritten(sentence: str) -> dict[str, str]:
    wrapped = sentence.replace(" ", "\n", 3).replace(" ", "  ", 2)
    curly = sentence.replace("'", "’").replace('"', "”").replace("-", "‑")
    return {
        "as it stands": sentence,
        "no full stop": sentence.rstrip(".。।؟?! "),
        "other line breaks": wrapped,
        "other marks": f"“{curly}”",
    }


def measure(language: str) -> list[tuple[str, bool, bool, str]]:
    """(what was done, is it a real quote, was it called exact, the quote)."""
    luck, tried = random.Random(3), []
    joined = [
        "\n\n".join(p["context"] for p in article["paragraphs"])
        for article in _download(XQUAD.format(language))
    ]
    texts = Texts([Text(str(i), text, []) for i, text in enumerate(joined)])
    whole = [f" {' '.join(w.spelled for w in words(text))} " for text in joined]
    some = [s for text in joined for s in sentences(text) if 8 <= len(words(s)) <= 200]
    for sentence in luck.sample(some, EACH):
        for how, quote in altered(sentence, luck.choice(some), luck).items():
            if not any(f" {' '.join(w.spelled for w in words(quote))} " in text for text in whole):
                tried.append((how, False, texts.check(quote).status == "exact", quote))
        for how, quote in rewritten(sentence).items():
            tried.append((how, True, texts.check(quote).status == "exact", quote))
    return tried


def main() -> None:
    with ProcessPoolExecutor(4) as pool:
        tried = [one for some in pool.map(measure, LANGUAGES) for one in some]
    for real, title in ((False, "Altered quotes called exact"), (True, "Real quotes called exact")):
        some = [(how, exact) for how, is_real, exact, _ in tried if is_real == real]
        print(f"{title}: {sum(exact for _, exact in some)} of {len(some)}")
        for how in dict.fromkeys(how for how, _ in some):
            these = [exact for name, exact in some if name == how]
            print(f"  {how}: {sum(these)} of {len(these)}")
    mistakes = [(how, quote) for how, real, exact, quote in tried if real != exact]
    for how, quote in mistakes[:12]:
        print(f"{how}: {quote[:200]!r}")


if __name__ == "__main__":
    main()
