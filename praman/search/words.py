"""Word search (BM25): finds passages that share words with the question. Rare words count more."""

import re
import unicodedata

import bm25s

# Chinese, Japanese, Thai, Lao, Burmese and Khmer are written without spaces between words.
SPACELESS = (
    "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
    "\U00020000-\U0003ffff"
)
_RUNS = re.compile(f"[{SPACELESS}]+|[^{SPACELESS}]+")
_JOINERS = dict.fromkeys(map(ord, "\u200c\u200d\u00ad"))  # invisible, and often left out


def tokens(text: str) -> list[str]:
    """The words of a text, in any script. The usual pattern, \\w+, breaks words at vowel signs."""
    text = unicodedata.normalize("NFKC", text).casefold().translate(_JOINERS)
    text = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text)
    found = []
    for word in text.split():
        for run in _RUNS.findall(word):
            if re.match(f"[{SPACELESS}]", run) and len(run) > 1:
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
        self.size = len(texts)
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

    def search(self, question: str, k: int) -> list[int]:
        """Passage positions, best first. Passages that share no word are left out."""
        asked = [w for w in tokens(question) if w in self.known]
        if not asked:
            return []
        found, scores = self._bm25.retrieve([asked], k=min(k, self.size), show_progress=False)
        return [int(i) for i, s in zip(found[0], scores[0], strict=True) if s > 0]
