"""Does a quote really stand in the documents? No model: it compares words, so it can't be talked
into anything, and gives the same result every time.

What is forgiven never changes the meaning: line breaks, the kind of quotation mark or dash,
punctuation, and the capital of the first letter. Everything else is a difference that is shown.
"Exact" says that the words are there. It can't say that the quote is fair or up to date, so every
place comes with the whole sentence around it."""

import re
import unicodedata
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal

from .search.words import SPACELESS

Status = Literal["exact", "shortened", "changed", "not_found", "held_back"]

LEFT_OUT = 200  # the most words that "..." may stand for
ALIKE = 0.6  # the share of a quote that must be the same before a place counts as its origin
FEWEST = 3  # words that must be the same for that, or any "30 days" would look like any other
COMPARED = 6  # places that are compared word by word, to find the closest
LONG = 200  # words. In a longer quote, very common words don't start a match: it would be slow
ODD = 20  # times that each word is repeated nearby. No real text does that
MOST_CUT, PARTS, STARTS = 1000, 20, 5000  # so that no odd quote can keep the server busy
AROUND = 400  # letters shown before and after a quote, if the sentence is that long
PLACES = 5  # documents that are listed for one quote

_SAME_SIGN = str.maketrans("‘’ʼ‐‑−", "'''---")
_CHUNK = re.compile(r"[^\s—]+")
_PART = re.compile(f"[{SPACELESS}]|[^{SPACELESS}]+")
_INVISIBLE = re.compile("[\u00ad\u200b-\u200d\u2060\ufeff]")
_BROKEN = re.compile(r"[^\W\d_][-\u00ad]\Z")  # a word cut at the end of a line
_GAP = re.compile(r"[\[(]\s*(?:…|\.\s?\.\s?\.)\s*[\])]|…|\.\s?\.\s?\.|\[[^\]]*\]")
_LINE_MARK = re.compile(r"\n[ \t]*>[ \t]?")  # Markdown puts it before each line of a quote
_MINUS = re.compile(
    r"(?:(?<=[^\S\n])|\A)[-–]\s+(?=[^\w\s]?\d)"
)  # "was - 5", but not a list's "- 5"
_LOSS = re.compile(r"[(（][^\w\s]?\d[\d.,']*[%‰]?[)）]")
_SIGNED = re.compile(r"[-+#§][^\w\s()\[\]\"'“”]{0,2}\d|\.\d")
_ONE_LETTER = re.compile(r"\[(\w)\](?=\w)")  # "[T]he": a writer's own capital
_SENTENCE = re.compile(r"(?<=[.!?।॥؟۔።])\s+|(?<=[。！？])|\n\s*\n")
_QUOTED = re.compile(
    "„([^„“”]+)[“”]|“([^“”]+)”|”([^“”]+)”|«([^«»]+)»|»([^«»]+)«|「([^「」]+)」|『([^『』]+)』"
    r'|(?<!\w)"([^"\n]+)"(?!\w)|^[ \t]*>[ \t]?(.+(?:\n[ \t]*>.*)*)',
    re.MULTILINE,
)


@dataclass(frozen=True)
class Word:
    key: str  # what is compared first: small letters, no hyphens inside
    spelled: str
    start: int
    end: int
    broken: bool = False  # it was cut at the end of a line, so its hyphen may not be real


def words(text: str) -> list[Word]:
    text = text.translate(_SAME_SIGN)
    minus = {match.end() for match in _MINUS.finditer(text)}
    # A dash between numbers is a range. Between words it only separates them.
    text = re.sub(r"(?<=\d)–(?=\d)", "-", text).replace("–", " ")
    found: list[Word] = []
    before: re.Match | None = None  # the first half of a word that goes on in the next line
    for chunk in _CHUNK.finditer(text):
        start = chunk.start()
        broken = bool(before and "\n" in text[before.end() : start] and text[start].isalpha())
        if before and broken:
            found.pop()
            start = before.start()
        plain = text[start : chunk.end()]
        if (
            plain.isascii() and plain.isalnum() and start not in minus
        ):  # most words, and much faster
            found.append(Word(plain.casefold(), plain, start, chunk.end()))
            before = None
            continue
        for part in _PART.finditer(text, start, chunk.end()):
            found += _trimmed(text, part.start(), part.end(), broken, part.start() in minus)
        cut = _BROKEN.search(text, chunk.start(), chunk.end())
        before = chunk if cut and found and found[-1].end >= chunk.end() - 1 else None
    return found


def _trimmed(text: str, start: int, end: int, broken: bool, minus: bool) -> list[Word]:
    """Without the punctuation around it. What belongs to a number stays: -5, .5, §5, and (5), which
    is how accountants write a loss."""
    percent, whole = [], text[start:end]
    while start < end and _is_edge(text[start]):
        if _SIGNED.match(text, start, end):
            break
        start += 1
    while start < end and _is_edge(text[end - 1]):
        end -= 1
    if end - start > 1 and text[end - 1] in "%‰":  # some write "5 %", and others "5%"
        percent = [Word(text[end - 1], text[end - 1], end - 1, end)]
        end -= 1
    if start == end:
        return percent
    spelled = _INVISIBLE.sub("", re.sub(r"\s+", "", text[start:end]))
    spelled = unicodedata.normalize("NFKC", "".join(map(_raised, spelled)))
    # The key is the same with and without a minus, so that a lost one is found and shown.
    key = re.sub(r"(?<=[^\W\d])-(?=[^\W\d])|\A-(?=\W?\d)", "", spelled).casefold()
    if _LOSS.search(whole):
        spelled = f"({spelled})"
    elif minus:
        spelled = f"-{spelled}"
    return [Word(key, spelled, start, end, broken), *percent]


def _is_edge(sign: str) -> bool:
    return unicodedata.category(sign)[0] == "P" and sign not in "%‰&@" or sign in "|`"


def _raised(sign: str) -> str:
    """Unicode's own tidying turns 10² into 102, and 1½ into 11/2."""
    kind = unicodedata.decomposition(sign).split(" ")[0]
    return {"<super>": "^", "<sub>": "_", "<fraction>": "+"}.get(kind, "") + sign


@dataclass
class Place:
    document: str
    before: str  # the rest of the sentence, up to the quote
    text: str  # the words as they stand in the document
    after: str
    times: int = 1  # how often the quote stands in this document


@dataclass
class Difference:
    quote: str  # empty when the quote leaves these words out
    document: str  # empty when the quote adds these words


@dataclass
class Checked:
    quote: str
    status: Status
    places: list[Place] = field(default_factory=list)
    differences: list[Difference] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)  # what each "..." or [...] stands for


class Text:
    """One document, ready for looking up quotes."""

    def __init__(self, name: str, text: str, held_back: list[str]):
        self.name, self.text = name, text
        self.words = words(text)
        self.at: dict[str, list[int]] = defaultdict(list)
        for i, word in enumerate(self.words):
            self.at[word.key].append(i)
        # Each word as one sign, so that Python's own fast search finds a row of words.
        self._sign = {key: chr(i) for i, key in enumerate(self.at)}
        self._line = "".join(self._sign[word.key] for word in self.words)
        self.hidden = set()  # positions of words that may be an order for the AI
        self.knows_hidden = True
        for part in held_back:
            keys = [word.key for word in words(part)]
            starts = self.find(keys, cuts=True)
            self.knows_hidden &= bool(starts) or not keys
            self.hidden |= {i for start in starts for i in range(start, start + len(keys))}

    def find(self, keys: list[str], cuts: bool = False) -> list[int]:
        """Where these words stand in a row. With `cuts`, also where that cuts a number in two."""
        if not keys or any(key not in self.at for key in keys):
            return []
        row, starts, cut, i = "".join(self._sign[key] for key in keys), [], 0, -1
        while (i := self._line.find(row, i + 1)) >= 0 and cut < MOST_CUT:
            if not cuts and (self._cuts(i - 1) or self._cuts(i + len(keys) - 1)):
                cut += 1
                continue
            starts.append(i)
            i += len(keys) - 1
        return starts

    def _cuts(self, i: int) -> bool:
        """True when a quote that ends after word `i` cuts something in two. Only in scripts without
        spaces: a number such as 一百三十, or a letter and its vowel sign."""
        if i < 0 or i + 1 >= len(self.words) or self.words[i].end != self.words[i + 1].start:
            return False
        left, right = self.words[i].spelled[-1], self.words[i + 1].spelled[0]
        both_numbers = all(unicodedata.numeric(c, None) is not None for c in (left, right))
        return both_numbers or unicodedata.category(right)[0] == "M"

    def find_parts(self, parts: list[list[str]]) -> list[tuple[int, int]] | None:
        """The parts of a quote with "..." in it, one after the other and close together."""
        if len(parts) > PARTS:
            return None
        best = None
        first, *later = [self.find(part) for part in parts]
        for start in first[:STARTS] if all(later) else []:
            ranges = [(start, start + len(parts[0]))]
            for part, starts in zip(parts[1:], later, strict=True):
                i = bisect_left(starts, ranges[-1][1])
                if i == len(starts) or starts[i] - ranges[-1][1] > LEFT_OUT:
                    break
                ranges.append((starts[i], starts[i] + len(part)))
            else:
                if not best or ranges[-1][1] - start < best[-1][1] - best[0][0]:
                    best = ranges
        return best

    def likely(self, keys: list[str]) -> list[tuple[int, int]]:
        """(votes, where) for the stretches that share words with these, best first."""
        votes = Counter()
        known = sorted({k for k in keys if k in self.at}, key=lambda k: len(self.at[k]))
        for key in known[:12]:  # the rarest say most
            position = keys.index(key)
            votes.update((i - position) // 8 for i in self.at[key][:2000])
        return [(count, eighth * 8) for eighth, count in votes.most_common(COMPARED)]

    def compare(self, keys: list[str], near: int) -> tuple[float, int, int]:
        """The words around `near` that match these best: (share that is the same, start, end)."""
        low = max(0, near - 8)
        window = [w.key for w in self.words[low : low + len(keys) * 5 // 4 + 30]]
        often = Counter(window)
        if len(keys) <= LONG and sum(often[key] for key in keys) > ODD * len(keys):
            return 0.0, 0, 0
        blocks = SequenceMatcher(None, keys, window, len(keys) > LONG).get_matching_blocks()[:-1]
        same = sum(block.size for block in blocks)
        if same < FEWEST:
            return 0.0, 0, 0
        first, last = blocks[0], blocks[-1]
        start = max(0, low + first.b - first.a)
        end = low + last.b + last.size + len(keys) - last.a - last.size
        return same / len(keys), start, min(len(self.words), end)

    def place(self, start: int, end: int) -> Place:
        """The quote in its sentence. Text that was held back is never shown."""
        low, high = self.words[start].start, self.words[end - 1].end
        limits = [0, len(self.text)]
        for i in range(start - 1, max(-1, start - 120), -1):
            if i in self.hidden:
                limits[0] = self.words[i].end
                break
        for i in range(end, min(len(self.words), end + 120)):
            if i in self.hidden:
                limits[1] = self.words[i].start
                break
        before = _SENTENCE.split(self.text[max(limits[0], low - AROUND) : low])[-1]
        after = self.text[high : min(limits[1], high + AROUND)]
        after = after[: stop.start()] if (stop := _SENTENCE.search(after)) else after
        return Place(self.name, _tidy(before), _tidy(self.text[low:high]), _tidy(after))


def _tidy(text: str) -> str:
    """One line. A space at an end stays, because it stands between the quote and its sentence."""
    return re.sub(r"\s+", " ", _INVISIBLE.sub("", text))


class Texts:
    """All documents of a key."""

    def __init__(self, documents: list[Text]):
        self._documents = documents

    def check(self, quote: str) -> Checked:
        plain = _ONE_LETTER.sub(r"\1", _LINE_MARK.sub("\n", quote))
        asked = words(plain)
        if not asked:
            return Checked(quote, "not_found")
        found = [
            (document, [(start, start + len(asked))], len(starts))
            for document in self._documents
            if (starts := document.find([w.key for w in asked]))
            for start in [
                min(
                    starts,
                    key=lambda s: len(_misspelled(asked, document.words[s : s + len(asked)])),
                )
            ]
        ]
        if found:
            return self._judge(quote, asked, found, "exact")

        parts = [part for piece in _GAP.split(plain) if (part := words(piece))]
        if _GAP.search(plain) and parts:
            keys = [[w.key for w in part] for part in parts]
            found = [(d, ranges, 1) for d in self._documents if (ranges := d.find_parts(keys))]
            if found:
                checked = self._judge(quote, [w for p in parts for w in p], found, "shortened")
                added = [_joined(some) for gap in _GAP.findall(plain) if (some := words(gap))]
                if added and checked.status != "held_back":  # "[not]" is not in the document
                    checked.status = "changed"
                    checked.differences += [Difference(f"[{one}]", "") for one in added]
                return checked
        return self._closest(quote, asked)

    def _judge(self, quote: str, asked: list[Word], found: list, status: Status) -> Checked:
        """All words are there in this order. What is left are capitals and hyphens."""
        shown = [f for f in found if not _touches(f[0].hidden, f[1][0][0], f[1][-1][1])]
        if not shown:
            return Checked(quote, "held_back")
        judged = []
        for document, ranges, times in shown:
            stand = [w for start, end in ranges for w in document.words[start:end]]
            judged.append((_misspelled(asked, stand), document, ranges, times))
        fewest = min(len(differences) for differences, *_ in judged)
        judged = [one for one in judged if len(one[0]) == fewest]
        differences, document, ranges, _ = judged[0]
        places = []
        for _, where, its_ranges, times in judged[:PLACES]:
            place = where.place(its_ranges[0][0], its_ranges[-1][1])
            place.times = times
            places.append(place)
        left_out = [
            _tidy(document.text[document.words[a].start : document.words[b - 1].end])
            for (_, a), (b, _) in zip(ranges, ranges[1:], strict=False)
            if a < b
        ]
        return Checked(quote, "changed" if differences else status, places, differences, left_out)

    def _closest(self, quote: str, asked: list[Word]) -> Checked:
        keys = [w.key for w in asked]
        likely = [(votes, at, d) for d in self._documents for votes, at in d.likely(keys)]
        likely.sort(key=lambda one: -one[0])
        near = [(*d.compare(keys, at), d) for _, at, d in likely[:COMPARED]]
        # The most words in common, and of those the shortest stretch.
        share, start, end, document = max(
            near, key=lambda n: (n[0], n[1] - n[2]), default=(0.0, 0, 0, None)
        )
        if document is None or share < ALIKE:
            return Checked(quote, "not_found")
        if _touches(document.hidden, start, end):
            return Checked(quote, "held_back")
        stand = document.words[start:end]
        differences = []
        there = [w.key for w in stand]
        same = SequenceMatcher(None, keys, there, len(keys) > LONG)
        for kind, a, b, c, d in same.get_opcodes():
            if kind == "equal":
                differences += _misspelled(asked[a:b], stand[c:d], first=a == 0)
            else:
                differences.append(Difference(_joined(asked[a:b]), _joined(stand[c:d])))
        return Checked(quote, "changed", [document.place(start, end)], differences)


def _touches(hidden: set[int], start: int, end: int) -> bool:
    return any(i in hidden for i in range(start, end))


def _joined(some: list[Word]) -> str:
    return " ".join(word.spelled for word in some)


def _misspelled(asked: list[Word], stand: list[Word], first: bool = True) -> list[Difference]:
    """Words that are the same but for a capital or a hyphen: 5 MW is not 5 mW."""
    found = []
    for i, (ours, theirs) in enumerate(zip(asked, stand, strict=False)):
        a, b = ours.spelled, theirs.spelled
        if ours.broken or theirs.broken:
            a, b = a.replace("-", ""), b.replace("-", "")
        if first and i == 0 and len(asked) > 1:
            a, b = a[:1].lower() + a[1:], b[:1].lower() + b[1:]
        if a != b:
            found.append(Difference(ours.spelled, theirs.spelled))
    return found


def in_draft(draft: str) -> list[tuple[str, bool]]:
    """The draft in pieces, as (text, is it a quote). Joined, they are the draft again. One or two
    words between quotation marks are mostly a name or irony, so they only count with a number."""
    pieces, end = [], 0
    for match in _QUOTED.finditer(draft):
        i = match.lastindex or 0
        inside = match[i]
        if len(words(inside)) < FEWEST and not any(c.isdigit() for c in inside):
            continue
        pieces += [(draft[end : match.start(i)], False), (inside, True)]
        end = match.end(i)
    return [piece for piece in [*pieces, (draft[end:], False)] if piece[0]]
