"""Can word search be better? Tries ideas on the saved signals (evals/signals.py), without a model.

    python -m evals.words

Each set is split in two halves by a fixed seed, and only the first half is used here. No idea that
changes the ranking met the rule that was written down before, so none was tried on the second half.
It counts in how many questions the right passage is among the first 20: of word search alone, and
after it was joined with meaning search, which is what the reranker gets."""

import math
import pickle
import random
import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np

from praman.search.fuse import fuse
from praman.search.words import SPACELESS, tokens
from praman.store.documents import searchable

from .check import chance
from .signals import SAVED, WIDE

SAME = {"english", "same language", "short document"}  # the rest is mixed, or another language


def first_half() -> list[dict]:
    """The questions whose right passage is known, each with the texts of its library."""
    found = []
    for name in ("choose", "mlqa"):
        saved = pickle.loads((SAVED / f"{name}.pickle").read_bytes())
        kinds, luck = defaultdict(list), random.Random(7)
        for asked in saved["questions"]:
            kinds[asked["kind"]].append(asked)
        for _, some in sorted(kinds.items()):
            luck.shuffle(some)
            for asked in some[::2]:
                library = saved["libraries"][asked["library"]]
                pairs = zip(library["names"], library["texts"], strict=True)
                texts = [searchable(title, text) for title, text in pairs]
                if asked["right"]:
                    found.append(asked | {"place": (name, asked["library"]), "texts": texts})
    return found


class Scores:
    """BM25 as a full table, so that everything in it can be changed."""

    def __init__(self, texts: list[str], words_of, k1: float, b: float):
        counted = [Counter(words_of(text)) for text in texts]
        self.column = {w: i for i, w in enumerate(dict.fromkeys(w for c in counted for w in c))}
        table = np.zeros((len(texts), len(self.column)), "float32")
        for row, count in enumerate(counted):
            for word, times in count.items():
                table[row, self.column[word]] = times
        length, held = table.sum(axis=1, keepdims=True), (table > 0).sum(axis=0)
        self.words_of, self.holds = words_of, table > 0
        self.rare = np.log(1 + (len(texts) - held + 0.5) / (held + 0.5))
        self.rarest = math.log(1 + (len(texts) + 0.5) / 0.5)  # a word that no passage holds
        self.weight = table / (table + k1 * (1 - b + b * length / length.mean()))

    def of(self, question: str) -> tuple[np.ndarray, np.ndarray]:
        """For each passage: its score, and the share of the question's rare words that it holds."""
        asked = Counter(self.words_of(question))
        known = [w for w in asked if w in self.column]
        at = [self.column[w] for w in known]
        scores = self.weight[:, at] @ (self.rare[at] * [asked[w] for w in known])
        whole = self.rare[at].sum() + self.rarest * (len(asked) - len(known))
        return scores, self.holds[:, at] @ self.rare[at] / max(whole, 1e-9)


def without_accents(word: str) -> str:
    plain = (c for c in unicodedata.normalize("NFD", word) if unicodedata.combining(c) <= 9)
    return unicodedata.normalize("NFC", "".join(plain))


def spaced(word: str) -> bool:
    return not re.match(f"[{SPACELESS}]", word)


def folded(text: str) -> list[str]:
    return [without_accents(w) if spaced(w) else w for w in tokens(text)]


def with_beginnings(text: str) -> list[str]:
    """A long word counts twice: as it is, and by its first five letters."""
    return tokens(text) + ["^" + w[:5] for w in folded(text) if spaced(w) and len(w) > 5]


def with_pieces(text: str) -> list[str]:
    """A long word counts as it is, and by every four letters in a row."""
    long = [w for w in folded(text) if spaced(w) and len(w) > 4]
    return tokens(text) + [w[i : i + 4] for w in long for i in range(len(w) - 3)]


def ranked(scores: np.ndarray, keep: np.ndarray) -> list[int]:
    best = np.argsort(-scores, kind="stable")[:WIDE]
    return [int(i) for i in best if scores[i] > 0 and keep[i]]


def main() -> None:
    asked, before = first_half(), None
    ideas = {  # the words of a text, k1, b, the least share of rare words, the most passages
        "today": (tokens, 1.5, 0.75, 0, WIDE),
        "k1 0.9, b 0.4": (tokens, 0.9, 0.4, 0, WIDE),
        "k1 2": (tokens, 2, 0.75, 0, WIDE),
        "b 1": (tokens, 1.5, 1, 0, WIDE),
        "without accents": (folded, 1.5, 0.75, 0, WIDE),
        "word and its beginning": (with_beginnings, 1.5, 0.75, 0, WIDE),
        "word and its pieces": (with_pieces, 1.5, 0.75, 0, WIDE),
        "holds 10% of rare words": (tokens, 1.5, 0.75, 0.1, WIDE),
        "holds 20% of rare words": (tokens, 1.5, 0.75, 0.2, WIDE),
        "holds 30% of rare words": (tokens, 1.5, 0.75, 0.3, WIDE),
        "only its first 5": (tokens, 1.5, 0.75, 0, 5),
        "only its first 10": (tokens, 1.5, 0.75, 0, 10),
        "no word search": (tokens, 1.5, 0.75, 0, 0),
    }
    for name, (words_of, k1, b, least, most) in ideas.items():
        made = {q["place"]: q["texts"] for q in asked}
        tables = {place: Scores(texts, words_of, k1, b) for place, texts in made.items()}
        hits: dict[str, list[bool]] = {"alone, same language": [], "alone, other": [], "joined": []}
        for q in asked:
            scores, share = tables[q["place"]].of(q["question"])
            words, right = ranked(scores, share >= least)[:most], set(q["right"])
            alone = "alone, same language" if q["kind"] in SAME else "alone, other"
            hits[alone].append(bool(right & set(words[:20])))
            joined = fuse(words, q["meaning"]) if words else q["meaning"]
            hits["joined"].append(bool(right & set(joined[:20])))
        before = before or hits
        print(name)
        for what, now in hits.items():
            better = sum(n > b for n, b in zip(now, before[what], strict=True))
            worse = sum(n < b for n, b in zip(now, before[what], strict=True))
            luck = min(1, 2 * chance(max(better, worse), min(better, worse)))
            print(f"  {what}: {sum(now)} of {len(now)}, +{better} -{worse}, p = {luck:.3f}")


if __name__ == "__main__":
    main()
