"""Reads a Word file (.docx): a zip with one XML file for the text and one for the styles."""

import io
import re
import zipfile
from xml.etree import ElementTree

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MOST = 50_000_000  # bytes: a small zip can hide a huge file


def read_word(raw: bytes) -> tuple[str, list[tuple[int, int, str]]]:
    """The text, and its headings as (start, level, words). Raises an error when this is not a Word
    file."""
    with zipfile.ZipFile(io.BytesIO(raw)) as folder:
        page = _open(folder, "word/document.xml")
        has_styles = "word/styles.xml" in folder.namelist()
        levels = _levels(_open(folder, "word/styles.xml")) if has_styles else {}
    texts, headings, at = [], [], 0
    for block in _blocks(page):
        text = _text(block)
        if text:
            style = _value(block, "pPr/pStyle")
            level = _level(_value(block, "pPr/outlineLvl")) or levels.get(style, 0)
            if level:
                headings.append((at, level, " ".join(text.split())))
            texts.append(text)
            at += len(text) + 2
    return "\n\n".join(texts), headings


def _open(folder, name: str):
    if folder.getinfo(name).file_size > MOST:
        raise ValueError("too large")
    xml = folder.read(name)
    if b"<!DOCTYPE" in xml[:2000]:  # Word never writes one, and it can be used to fill the memory
        raise ValueError("not from Word")
    return ElementTree.fromstring(xml)  # noqa: S314 - without a DOCTYPE nothing can expand


def _levels(styles) -> dict[str, int]:
    """The heading level of each style. A style takes over what it doesn't say from its parent."""
    own, parent = {}, {}
    for style in styles.iter(f"{_W}style"):
        name = style.get(f"{_W}styleId", "")
        known = re.fullmatch(r"heading ([1-9])", _value(style, "name").lower())  # in any language
        said = _value(style, "pPr/outlineLvl")
        if said or known:
            own[name] = _level(said) if said else int(known[1])  # pyright: ignore
        parent[name] = _value(style, "basedOn")
    found = {}
    for name in parent:
        at = name
        for _ in range(10):  # a broken file can go in circles
            if at in own or at not in parent:
                break
            at = parent[at]
        found[name] = own.get(at, 0)
    return found


def _level(said: str) -> int:
    """Word counts from 0, and 9 means normal text. Here 0 means that, and 1 is the highest."""
    return int(said) + 1 if said in set("012345678") else 0


def _value(part, path: str) -> str:
    found = part.find("/".join(_W + step for step in path.split("/")))
    return "" if found is None else found.get(f"{_W}val", "")


def _blocks(xml):
    """Paragraphs, and table rows as one line each, in the order of the page."""
    for part in xml:
        if part.tag in (f"{_W}p", f"{_W}tr"):
            yield part
        else:
            yield from _blocks(part)


def _text(block) -> str:
    if block.tag == f"{_W}tr":
        cells = (" ".join(filter(None, map(_text, _blocks(cell)))) for cell in block)
        return " | ".join(filter(None, cells))
    pieces = {f"{_W}tab": "\t", f"{_W}br": "\n"}
    return "".join(
        (part.text or "") if part.tag == f"{_W}t" else pieces.get(part.tag, "")
        for part in block.iter()
    ).strip()
