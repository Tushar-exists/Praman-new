"""Does outline search find the right section of a book more often?

    python -m evals.outline save    # what the real model says about the books and the questions
    python -m evals.outline dev     # compares the ways to score a section, to choose one
    python -m evals.outline test    # the chosen way, which is the product's, on other questions

SearchTome: 413 sections of 6 English textbooks, with questions that a language model wrote
(https://huggingface.co/datasets/meghanadh/SearchTome, CC BY-SA 4.0, revision 48d3b354). Its files
belong in data/signals/outline/searchtome. It names each section but not the chapter above it, so
this measures headings and whole sections, and not what a longer path adds.

The rule, written down before the first number was seen. Choose on dev: the way with the most right
sections in first place when it joins word and meaning search. Within half a point, the simplest.
Say that it helps only if on test it beats both other lists of the same questions with p < 0.05:
words and meaning without it, and words and meaning with meaning counted twice. The second one is
there because outline search also looks at meaning, and a list that counts twice changes the order
by itself."""

import json
import pickle
import random
import sys
from pathlib import Path

import numpy as np

from praman.documents import split
from praman.models import Embedder
from praman.pipeline import WIDE
from praman.search.fuse import fuse
from praman.search.meaning import nearest
from praman.search.outline import MOST, Outline
from praman.search.words import WordIndex
from praman.store.documents import searchable

from .check import chance

FOLDER = Path("data/signals/outline")
BOOKS = FOLDER / "searchtome"
SAVED = FOLDER / "books.pickle"
ASKED = {"dev": 1000, "test": 300}  # at most, from each book. Dev has up to 346, test up to 1996


def rows(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text("utf-8").splitlines()]


def save() -> None:
    embedder, books = Embedder(), {}
    for folder in sorted(path for path in BOOKS.iterdir() if (path / "corpus.jsonl").exists()):
        sections = rows(folder / "corpus.jsonl")
        titles = [" ".join(section["title"].split()) for section in sections]
        found = [
            (number, text)
            for number, section in enumerate(sections)
            for text in split(f"# {titles[number]}\n\n{section['content']}")
        ]
        texts = [searchable(folder.name, text) for _, text in found]
        book = {
            "texts": texts,
            "section_of": [number for number, _ in found],
            "vectors": embedder.passages(texts),
            "titles": embedder.passages([searchable(folder.name, title) for title in titles]),
            "names": titles,
        }
        place = {section["title"]: number for number, section in enumerate(sections)}
        for part, most in ASKED.items():
            asked = rows(folder / f"{part}.jsonl")
            asked = random.Random(41).sample(asked, min(most, len(asked)))
            book[part] = [
                (q["query"], place[q["gold_doc_title"]], embedder.question(q["query"]))
                for q in asked
            ]
        books[folder.name] = book
        print(folder.name, len(titles), "sections,", len(texts), "passages", flush=True)
    SAVED.write_bytes(pickle.dumps(books))


def ways(book: dict) -> dict:
    """The ways to score a section that are compared. Each turns a question into passages."""
    vectors, titles, section_of = book["vectors"], book["titles"], book["section_of"]
    held = [[i for i, one in enumerate(section_of) if one == s] for s in range(len(titles))]
    whole = WordIndex(
        [
            f"{name}\n" + "\n".join(book["texts"][i] for i in passages)
            for name, passages in zip(book["names"], held, strict=True)
        ]
    )

    def in_sections(order, close) -> list[int]:
        best = [sorted(held[s], key=lambda i: -close[i])[:MOST] for s in order]
        return [i for passages in best for i in passages][:WIDE]

    def with_title(weight: float):
        def search(_, vector):
            close = vectors @ vector
            score = np.array([max(close[some]) for some in held]) + weight * (titles @ vector)
            return in_sections(np.argsort(-score, kind="stable"), close)

        return search

    def title_only(_, vector):
        return in_sections(np.argsort(-(titles @ vector), kind="stable"), vectors @ vector)

    def words_of_section(question, vector):
        return in_sections(whole.search(question, WIDE), vectors @ vector)

    return {
        "best passage only": with_title(0),
        "title only": title_only,
        "best passage + half the title": with_title(0.5),
        "best passage + title": with_title(1),
        "words of the whole section": words_of_section,
    }


def product(book: dict) -> dict:
    """The search as the product runs it."""
    outline = Outline(book["section_of"], dict(enumerate(book["titles"])))
    return {"outline": lambda _, vector: outline.search(book["vectors"], vector, WIDE)}


def places(book: dict, part: str, searches: dict) -> dict[str, list[int]]:
    """The place of the right section in every list, for each question. 999 when it is missing."""
    index, found = WordIndex(book["texts"]), {}
    for question, right, vector in book[part]:
        words, meaning = index.search(question, WIDE), nearest(book["vectors"], vector, WIDE)
        lists = {
            "words": words,
            "meaning": meaning,
            "words + meaning": fuse(words, meaning),
            "words + meaning + meaning again": fuse(words, meaning, meaning),
        }
        for name, search in searches.items():
            extra = search(question, vector)
            lists[name] = extra
            lists[f"words | {name}"] = fuse(words, extra)
            lists[f"meaning | {name}"] = fuse(meaning, extra)
            lists[f"words + meaning | {name}"] = fuse(words, meaning, extra)
        for name, ranking in lists.items():
            sections = list(dict.fromkeys(book["section_of"][i] for i in ranking))
            place = sections.index(right) + 1 if right in sections else 999
            found.setdefault(name, []).append(place)
    return found


def score(part: str) -> None:
    """Prints how often the right section is in first place, and in the first 3."""
    books = pickle.loads(SAVED.read_bytes())
    each = [
        places(book, part, ways(book) if part == "dev" else product(book))
        for book in books.values()
    ]
    total = {way: [place for one in each for place in one[way]] for way in each[0]}
    print(
        f"{part}, {len(total['words'])} questions. In % first, in the first 3, and first by book:"
    )
    print(" " * 50, ", ".join(books))
    for way, found in total.items():
        by_book = " ".join(f"{share(one[way], 1):3.0f}" for one in each)
        print(f"{way:48} {share(found, 1):5.1f} {share(found, 3):5.1f}   {by_book}")
    if part == "test":
        for other in ("words + meaning", "words + meaning + meaning again"):
            for most in (1, 3):
                against(total["words + meaning | outline"], total[other], most, other)


def against(ours: list[int], theirs: list[int], most: int, name: str) -> None:
    better = sum(a <= most < b for a, b in zip(ours, theirs, strict=True))
    worse = sum(b <= most < a for a, b in zip(ours, theirs, strict=True))
    luck = chance(better, worse)
    print(f"with outline, not {name}, in first {most}: {better}. Opposite: {worse}. p = {luck:.2g}")


def share(places: list[int], most: int) -> float:
    return 100 * sum(place <= most for place in places) / len(places)


if __name__ == "__main__":
    if not BOOKS.is_dir():
        sys.exit(f"SearchTome is not in {BOOKS}. See the top of evals/outline.py.")
    save() if sys.argv[1] == "save" else score(sys.argv[1])
