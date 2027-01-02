"""Which headings stand above each passage, from the chapter down to its own.

It only looks: where passages are cut is decided in documents.py. Word files and PDFs with bookmarks
name their headings themselves, and so does Markdown. In other texts they are guessed."""

import re
from bisect import bisect_left, bisect_right
from typing import NamedTuple

from .documents import _HEADING, _MARKUP, _is_heading

Heading = tuple[int, int, str]  # where it starts in the text, its level from 1, and its words

DEEPEST = 9  # Word has nine levels
GUESSED = 10  # a heading that doesn't show its level stands below all that do
LONGEST = 200  # letters of a heading that are kept
_NUMBER = re.compile(r"(\d{1,3}(?:[.．]\d{1,3})*)(?:\s|[.．)）、])")  # "3 ", "3.2 ", "3)"
_BLOCK = re.compile(r"(?:^.*\S.*$\n?)+", re.MULTILINE)


class Section(NamedTuple):
    start: int
    body: int  # where its heading ends
    end: int
    path: tuple[str, ...]


def paths(text: str, passages: list[str], headings: list[Heading]) -> list[tuple[str, ...]]:
    """The headings above each passage, and () when there are none."""
    letters, sections = _sections(text, headings or _in_text(text))
    starts = [section.start for section in sections]
    found, after = [], 0
    for passage in passages:
        part = _letters(passage)
        at = letters.find(part, after)
        begin = after if at < 0 else at
        end = begin + len(part)
        after = after if at < 0 else end
        # A PDF passage can hold the end of one section and the start of the next. Most text wins.
        # Of two headings without text, the later one does.
        held = sections[bisect_right(starts, begin) - 1 : bisect_left(starts, end)]
        sizes = [max(0, min(end, one.end) - max(begin, one.body)) for one in held]
        found.append(held[max(range(len(held)), key=lambda i: (sizes[i], i))].path)
    return found


def _sections(text: str, headings: list[Heading]) -> tuple[str, list[Section]]:
    """The letters of the text without spaces, and its sections. All places are counted in these
    letters, because a passage has other spaces than the text it was cut from."""
    parts = [_letters(_MARKUP.sub("", text[: headings[0][0] if headings else len(text)]))]
    sections = [Section(0, 0, len(parts[0]), ())]
    above: list[tuple[int, str]] = []
    for place, (at, level, title) in enumerate(headings, 1):
        until = headings[place][0] if place < len(headings) else len(text)
        part, own = _letters(_MARKUP.sub("", text[at:until])), _letters(title)
        above = [one for one in above if one[0] < level] + [(level, title[:LONGEST])]
        start = sections[-1].end
        body = start + len(own) if part.startswith(own) else start
        path = tuple(title for _, title in above)
        sections.append(Section(start, body, start + len(part), path))
        parts.append(part)
    return "".join(parts), sections


def _in_text(text: str) -> list[Heading]:
    """Markdown signs when there are any. Else short lines, and the numbers they start with."""
    found = []
    for line in _HEADING.finditer(text):
        signs, *words = line[0].split()
        if words:
            found.append((line.start(), len(signs), " ".join(words).replace("**", "")))
    if found:
        return found
    for block in _BLOCK.finditer(text):
        plain = " ".join(block[0].split())
        if _is_heading(block[0].strip(), plain):
            number = _NUMBER.match(plain)
            level = min(len(re.split("[.．]", number[1])), DEEPEST) if number else GUESSED
            found.append((block.start(), level, plain))
    return found


def _letters(text: str) -> str:
    return "".join(text.split())
