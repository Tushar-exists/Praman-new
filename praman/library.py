"""Turns uploaded files into passages."""

import io
import re

from .data import Passage, passage_id

WORDS = 110  # close to the length of the passages the default thresholds were tuned on
_MARKUP = re.compile(r"^ {0,3}(?:#{1,6}|[-*>]) +|\*\*", re.MULTILINE)
_SENTENCE = re.compile(r"(?<=[.!?।])\s+")


class Unreadable(ValueError):
    """The message is shown to the person who uploaded the file."""


def read_document(raw: bytes) -> str:
    if raw.startswith(b"%PDF"):
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError

        try:
            text = "\n\n".join(page.extract_text() for page in PdfReader(io.BytesIO(raw)).pages)
        except PyPdfError as error:
            raise Unreadable("This PDF is damaged or locked.") from error
        if not text.strip():
            raise Unreadable("This PDF holds only pictures of text. Try one with real text.")
        return text
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise Unreadable("Use a PDF, or a plain text or Markdown file.") from error
    if not text.strip():
        raise Unreadable("There is no text in this file.")
    return _MARKUP.sub("", text)


def split(text: str, title: str) -> list[Passage]:
    """Passages of whole sentences. A sentence that is longer than a passage stays in one piece."""
    passages, current, length = [], [], 0
    for paragraph in re.split(r"\n\s*\n", text):
        for sentence in _SENTENCE.split(" ".join(paragraph.split())):
            words = len(sentence.split())
            if current and length + words > WORDS:
                passages.append(" ".join(current))
                current, length = [], 0
            if words:
                current.append(sentence)
                length += words
    if current:
        passages.append(" ".join(current))
    return [Passage(passage_id(title + text), title, text) for text in dict.fromkeys(passages)]
