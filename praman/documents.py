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

# Signs that are left out of a passage: a line of only signs, a heading, a list, a quote and bold.
# "- 5" and "> 5" stay, because they can also be a minus and "more than", and so does 2**3.
_MARKUP = re.compile(
    r"^[ \t|:+]*(?:[-*_=][ \t|:+]*){3,}$"
    r"|^ {0,3}(?:#{1,6}(?: +|$)|\* +|[->] +(?!\s*\S*\d))"
    r"|(?<![0-9A-Za-z)])\*\*|\*\*(?!\d)",
    re.MULTILINE,
)
_HEADING = re.compile(r"^( {0,3}#{1,6} .*)$", re.MULTILINE)
_UNDERLINED = re.compile(r"(?:(?<=\n\n)|\A)([^\s#>*|-].*)\n(?:={3,}|-{3,})$", re.MULTILINE)
_CODE = re.compile(r"^[ \t]*(```|~~~).*\n(?:.*\n)*?[ \t]*\1.*$", re.MULTILINE)
_LINE_BREAK = re.compile(rf"(?<=[{SPACELESS}])\n\s*(?=[{SPACELESS}])")
# The line break before a list item or a table row means something. Others only fill the page.
_NEW_LINE = re.compile(r"\n(?=[ \t]*(?:[-*+•]|\d{1,3}[.)])[ \t])|\n(?=[^\n|]*\|)|(?<=\|)\n")
_SENTENCE_END = re.compile(r"\n|(?<=[.!?।॥؟۔።])\s+|(?<=[。！？])|$")
# Where a passage may end. Not after one or two letters ("Dr.", "e.g."), and not before a closing
# quotation mark. Where words have no spaces between them, a space is the end of a thought.
_CUT = re.compile(
    r"\n"
    r"|(?<=[.!?।॥؟۔።])(?<!\b\w\.)(?<!\b\w\w\.)[\"'”’»)\]]*\s+"
    r"|(?<=[。！？])[”’」』）]*"
    rf"|(?<=[{SPACELESS}])\s+(?=[{SPACELESS}])"
    r"|$"
)
# A letter without spaces around it keeps its vowel signs.
_UNIT = re.compile(rf"([{SPACELESS}](?:(?!\w)[{SPACELESS}]){{0,5}})|[^\s{SPACELESS}]{{1,40}}")
_SIGN = re.compile(r"[\d!-/:-@\[-`{-~]")  # digits, and the signs of addresses and code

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
    the Markdown signs are tidied. All words of the text are in a passage."""
    passages = []
    for section in _sections(text):
        cuts = []  # [start, end, size]
        for start, end, size in _pieces(section):
            # A heading, or the condition of a rule, stays with what follows.
            if cuts and (cuts[-1][2] < TAIL or cuts[-1][2] + size <= WORDS):
                cuts[-1][1:] = end, cuts[-1][2] + size
            else:
                cuts.append([start, end, size])
        if len(cuts) > 1 and cuts[-1][2] < TAIL and cuts[-1][2] + cuts[-2][2] <= WORDS + TAIL:
            _, end, _ = cuts.pop()  # it may be the condition of the rule before it
            cuts[-1][1] = end
        passages += [section[start:end] for start, end, _ in cuts]
    if not passages:  # nothing but signs, such as a line of dashes
        raise Unreadable(EMPTY)
    return list(dict.fromkeys(passages))


def _sections(text: str) -> list[str]:
    """Each heading with the text under it. A title right above a heading stays with it."""
    sections, only_headings = [[]], True
    for block, plain in _blocks("\n".join(line.rstrip() for line in text.splitlines())):
        if not plain:
            continue
        heading = _is_heading(block, plain)
        if heading and not only_headings:
            sections.append([])
        only_headings = heading and (only_headings or not sections[-1])
        sections[-1].append(plain)
    return ["\n".join(section) for section in sections]


def _blocks(text: str):
    """Each paragraph, heading, list, table and piece of code: as written, and tidied."""
    end = 0
    for code in [*_CODE.finditer(text), None]:
        prose = _UNDERLINED.sub(r"# \1", text[end : code.start() if code else len(text)])
        for block in re.split(r"\n{2,}", _HEADING.sub(r"\n\n\1\n\n", prose)):
            lines = [_MARKUP.sub("", line) for line in _NEW_LINE.split(block)]
            lines = [" ".join(_LINE_BREAK.sub("", line).split()) for line in lines]
            yield block.strip(), "\n".join(filter(None, lines))
        if code:  # in code, a "#" is no heading and every line counts
            yield code[0], re.sub(r"\n{2,}", "\n", code[0])
            end = code.end()


def _is_heading(block: str, plain: str) -> bool:
    """A Markdown heading, or a short line on its own that doesn't end like a sentence."""
    if block.startswith("#"):
        return True
    alone = "\n" not in block and block[0] not in "-*+•>" and "|" not in block
    return alone and plain[-1:] not in ".!:;,।॥۔。！：；" and _size(plain) <= TITLE


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def _pieces(text: str):
    """The (start, end, size) of each sentence. One that is longer than a passage is cut, because
    the models would silently ignore its end."""
    begin = 0
    for stop in _CUT.finditer(text):
        start = end = begin
        size = 0.0
        for unit in _UNIT.finditer(text, begin, stop.end()):
            weight = _weight(unit)
            if size and size + weight > WORDS:
                yield start, end, size
                size = 0.0
            if not size:
                start = unit.start()
            end, size = unit.end(), size + weight
        if size:
            yield start, end, size
        begin = stop.end()


def _weight(unit: re.Match) -> float:
    """In words. The models read 512 tokens and a passage has up to 150 words, so this counts a
    unit that gives them more than 3 tokens as several: 1,234,567.89 has 9, an address 20."""
    letters = len(unit[0])
    if unit[1]:
        return letters / 2  # without spaces, two signs are about a word
    if letters < 6:
        return 1
    return max(1, letters // (3 if len(_SIGN.findall(unit[0])) > 3 else 8))


def _size(text: str) -> float:
    return sum(map(_weight, _UNIT.finditer(text)))
