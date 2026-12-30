"""Turns an uploaded file into passages."""

import io
import re
from pathlib import Path

from .problem import Problem
from .search.words import SPACELESS
from .word_file import read_word

WORDS = 110  # in a passage: short enough for the models to read whole

_MARKUP = re.compile(r"^ {0,3}(?:#{1,6}|[-*>]) +|\*\*", re.MULTILINE)
_LINE_BREAK = re.compile(rf"(?<=[{SPACELESS}])[ \t]*\n\s*(?=[{SPACELESS}])")
_SENTENCE_END = re.compile(r"\n|(?<=[.!?।॥؟۔።])\s+|(?<=[。！？])|$")
_UNIT = re.compile(rf"[{SPACELESS}]|[^\s{SPACELESS}]{{1,40}}")

WRONG_KIND = "Use a PDF, Word (.docx), or a text or Markdown file saved as UTF-8."
EMPTY = "There is no text in this file."


class Unreadable(Problem):
    def __init__(self, message: str):
        super().__init__(422, message)


def read(raw: bytes, name: str = "") -> str:
    begins = {".pdf": b"%PDF", ".docx": b"PK"}.get(Path(name).suffix.lower(), b"")
    if not raw.startswith(begins):
        raise Unreadable("The name and the content of this file don't fit together.")
    if raw.startswith(b"%PDF"):
        text = _read_pdf(raw)
        if not text.strip():
            raise Unreadable("This PDF holds only pictures of text. Try one with real text.")
        return text
    if raw.startswith(b"PK"):
        try:
            text = read_word(raw)
        except Exception as error:  # some other zip, or a damaged file
            raise Unreadable(WRONG_KIND) from error
        if not text:
            raise Unreadable(EMPTY)
        return text
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise Unreadable(WRONG_KIND) from error
    if "\0" in text:
        raise Unreadable(WRONG_KIND)
    if not text.strip():
        raise Unreadable(EMPTY)
    return _MARKUP.sub("", text)


def _read_pdf(raw: bytes) -> str:
    from pypdf import PdfReader

    try:
        return "\n\n".join(page.extract_text() for page in PdfReader(io.BytesIO(raw)).pages)
    except Exception as error:  # a broken PDF can fail in almost any way inside the parser
        raise Unreadable("This PDF is damaged or locked.") from error


def split(text: str) -> list[str]:
    """Passages of whole sentences. Each is an unbroken piece of the text, so a quote from it is a
    quote from the document. Only the white space is tidied."""
    paragraphs = re.split(r"\n\s*\n", text)
    text = "\n".join(" ".join(_LINE_BREAK.sub("", p).split()) for p in paragraphs)
    passages, start, end, size = [], 0, 0, 0
    for piece_start, piece_end, piece_size in _pieces(text):
        if size and size + piece_size > WORDS:
            passages.append(text[start:end])
            size = 0
        if not size:
            start = piece_start
        end, size = piece_end, size + piece_size
    if size:
        passages.append(text[start:end])
    return list(dict.fromkeys(p.strip() for p in passages))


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
            weight = 0.5 if re.match(f"[{SPACELESS}]", unit[0]) else 1  # two signs, about a word
            if size + weight > WORDS:
                yield start, end, size
                size = 0.0
            if not size:
                start = unit.start()
            end, size = unit.end(), size + weight
        if size:
            yield start, end, size
        begin = stop.end()
