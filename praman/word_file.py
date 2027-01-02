"""Reads the text of a Word file (.docx): a zip with one XML file for the text."""

import io
import zipfile
from xml.etree import ElementTree

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MOST = 50_000_000  # bytes: a small zip can hide a huge file


def read_word(raw: bytes) -> str:
    """Raises an error when this is not a Word file."""
    with zipfile.ZipFile(io.BytesIO(raw)) as folder:
        if folder.getinfo("word/document.xml").file_size > MOST:
            raise ValueError("too large")
        xml = folder.read("word/document.xml")
    if b"<!DOCTYPE" in xml[:2000]:  # Word never writes one, and it can be used to fill the memory
        raise ValueError("not from Word")
    page = ElementTree.fromstring(xml)  # noqa: S314 - without a DOCTYPE there is nothing to expand
    return "\n\n".join(filter(None, map(_text, _blocks(page))))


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
