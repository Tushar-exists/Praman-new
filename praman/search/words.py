"""Word search (BM25): finds passages that share words with the question. Rare words count more."""

import re
import unicodedata

import bm25s
import numpy as np

# Chinese, Japanese, Thai, Lao, Burmese and Khmer are written without spaces between words.
SPACELESS = (
    "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
    "\U00020000-\U0003ffff"
)
_SPACELESS = re.compile(f"[{SPACELESS}]")
_RUNS = re.compile(f"[{SPACELESS}]+|[^{SPACELESS}]+")
_JOINERS = "\u200c\u200d\u00ad"  # invisible, and often left out


class _Signs(dict):
    """What becomes of each sign: letters, marks and digits stay, joiners go, the rest is a space.
    Each sign is looked up once and then remembered, because a long text asks for it often."""

    def __missing__(self, code: int) -> str:
        sign = chr(code)
        kept = sign if unicodedata.category(sign)[0] in "LMN" else " "
        self[code] = "" if sign in _JOINERS else kept
        return self[code]


_SIGNS = _Signs()


def tokens(text: str) -> list[str]:
    """The words of a text, in any script. The usual pattern, \\w+, breaks words at vowel signs."""
    text = unicodedata.normalize("NFKC", text).casefold().translate(_SIGNS)
    found = []
    for word in text.split():
        for run in _RUNS.findall(word):
            if _SPACELESS.match(run) and len(run) > 1:
                found += [run[i : i + 2] for i in range(len(run) - 1)]  # pairs stand in for words
            else:
                found.append(run)
    return found


def holds(text: str, part: str) -> bool:
    """True when the words of `part` stand in `text`, in the same order."""
    whole, piece = f" {' '.join(tokens(text))} ", " ".join(tokens(part))
    return bool(piece) and f" {piece} " in whole


def same(answer: str, expected: str) -> bool:
    """The answer holds the whole expected one, or they share at least half of their words, as in
    the public benchmark (an F1 of 0.5). Every number must be the same: "20 days" shares half its
    words with "18 days"."""
    ours, theirs = tokens(answer), tokens(expected)
    numbers = [{w for w in words if any(map(str.isdigit, w))} for words in (ours, theirs)]
    shared = sum(min(ours.count(w), theirs.count(w)) for w in set(theirs))
    alike = shared > 0 and 4 * shared >= len(ours) + len(theirs)
    return numbers[0] == numbers[1] and (alike or holds(answer, expected))


class WordIndex:
    def __init__(self, texts: list[str]):
        words = [tokens(t) for t in texts]
        self.known = {w for text in words for w in text}
        self._bm25 = bm25s.BM25()
        if self.known:
            self._bm25.index(words, show_progress=False)

    def can_match(self, question: str) -> bool:
        """False when the documents hold none of the question's words, as with another language.
        A number alone doesn't count: '2002' matches in any language, and mostly by accident."""
        asked = tokens(question)
        real = [w for w in asked if not w.isnumeric()]
        return any(w in self.known for w in real or asked)

    def holders(self, question: str) -> list[set[int]]:
        """For each word of the question that the documents know, the passages that hold it."""
        asked = sorted(set(tokens(question)) & self.known)
        return [set(np.flatnonzero(self._bm25.get_scores([word])).tolist()) for word in asked]

    def search(self, question: str, k: int) -> list[int]:
        """Passage positions, best first. Passages that share no word are left out. Of two that are
        equally good, the one that was added first comes first, so the order is always the same."""
        asked = [w for w in tokens(question) if w in self.known]
        if not asked:
            return []
        scores = self._bm25.get_scores(asked)
        return [int(i) for i in np.argsort(-scores, kind="stable")[:k] if scores[i] > 0]
