"""Turns an uploaded file into passages."""

import re
from pathlib import Path

from .pdf_file import TooSlow, read_pdf
from .problem import Problem
from .search.words import SPACELESS
from .word_file import read_word

WORDS = 110  # in a passage: short enough for the models to read whole
TAIL = 40  # a shorter rest of a section stays with the passage before it
TITLE = 12  # words: a longer line without a full stop is not a heading

_MARKUP = re.compile(r"^ {0,3}(?:#{1,6}|[-*>]) +|\*\*", re.MULTILINE)
_HEADING = re.compile(r"^( {0,3}#{1,6} .*)$", re.MULTILINE)
_LINE_BREAK = re.compile(rf"(?<=[{SPACELESS}])[ \t]*\n\s*(?=[{SPACELESS}])")
_SENTENCE_END = re.compile(r"\n|(?<=[.!?।॥؟۔።])\s+|(?<=[。！？])|$")
_UNIT = re.compile(rf"[{SPACELESS}]|[^\s{SPACELESS}]{{1,40}}")

WRONG_KIND = "Use a PDF, Word (.docx), or a text or Markdown file saved as UTF-8."
EMPTY = "There is no text in this file."


class Unreadable(Problem):
    def __init__(self, message: str):
        super().__init__(422, message)


def read(raw: bytes, name: str = "") -> tuple[str, list]:
    """The text, and the headings that a Word file or a PDF names itself: see headings.py."""
    begins = {".pdf": b"%PDF", ".docx": b"PK"}.get(Path(name).suffix.lower(), b"")
    if not raw.startswith(begins):
        raise Unreadable("The name and the content of this file don't fit together.")
    if raw.startswith(b"%PDF"):
        try:
            text, headings = read_pdf(raw)
        except TooSlow as error:
            raise Unreadable("This PDF takes too long to read. Try it in smaller parts.") from error
        except ValueError as error:
            raise Unreadable("This PDF is damaged or locked.") from error
        if not text.strip():
            raise Unreadable("This PDF holds only pictures of text. Try one with real text.")
        return text, headings
    if raw.startswith(b"PK"):
        try:
            text, headings = read_word(raw)
        except Exception as error:  # some other zip, or a damaged file
            raise Unreadable(WRONG_KIND) from error
        if not text:
            raise Unreadable(EMPTY)
        return text, headings
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise Unreadable(WRONG_KIND) from error
    if "\0" in text:
        raise Unreadable(WRONG_KIND)
    if not text.strip():
        raise Unreadable(EMPTY)
    return text, []


def split(text: str) -> list[str]:
    """Passages of whole sentences that never cross into the next section. Each is an unbroken
    piece of the text, so a quote from it is a quote from the document. Only the white space and
    the Markdown signs are tidied."""
    passages = []
    for section in _sections(text):
        cuts, size = [], 0
        for start, end, words in _pieces(section):
            if not cuts or size + words > WORDS:
                cuts.append((start, end))
                size = 0
            cuts[-1] = (cuts[-1][0], end)
            size += words
        if len(cuts) > 1 and size < TAIL:  # it may be the condition of the rule before it
            _, end = cuts.pop()
            cuts[-1] = (cuts[-1][0], end)
        passages += [section[start:end].strip() for start, end in cuts]
    return list(dict.fromkeys(passages))


def _sections(text: str) -> list[str]:
    """Each heading with the text under it. A title right above a heading stays with it."""
    sections, only_headings = [""], True
    for block in re.split(r"\n\s*\n", _HEADING.sub(r"\n\n\1\n\n", text)):
        plain = " ".join(_LINE_BREAK.sub("", _MARKUP.sub("", block)).split())
        if not plain:
            continue
        heading = _is_heading(block.strip(), plain)
        if heading and not only_headings:
            sections.append("")
        only_headings = heading and (only_headings or not sections[-1])
        sections[-1] += ("\n" if sections[-1] else "") + plain
    return sections


def _is_heading(block: str, plain: str) -> bool:
    """A Markdown heading, or a short line on its own that doesn't end like a sentence."""
    if block.startswith("#"):
        return True
    alone = "\n" not in block and not _MARKUP.match(block) and "|" not in block
    return alone and _size(plain) <= TITLE and not re.search(r"[.!:;,।॥۔。！：；]$", plain)


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def _pieces(text: str):
    """The (start, end, size) of each sentence. One that is longer than a passage is cut, because
    the models would silently ignore its end."""
    begin = 0
    for stop in _SENTENCE_END.finditer(text):
        start = end = begin
        size = 0.0
        for unit in _UNIT.finditer(text, begin, stop.start()):
            weight = _weight(unit[0])
            if size + weight > WORDS:
                yield start, end, size
                size = 0.0
            if not size:
                start = unit.start()
            end, size = unit.end(), size + weight
        if size:
            yield start, end, size
        begin = stop.end()


def _weight(unit: str) -> float:
    return 0.5 if re.match(f"[{SPACELESS}]", unit) else 1  # two signs are about a word


def _size(text: str) -> float:
    return sum(_weight(unit) for unit in _UNIT.findall(text))
