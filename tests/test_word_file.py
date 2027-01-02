"""Word files, made here by hand so that nothing else is needed."""

import io
import zipfile

import pytest

from praman.documents import Unreadable, read

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def word(body: str) -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as folder:
        folder.writestr(
            "word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>"
        )
    return file.getvalue()


def p(*texts: str) -> str:
    return "<w:p>" + "".join(f"<w:r><w:t>{text}</w:t></w:r>" for text in texts) + "</w:p>"


def test_paragraphs_and_tables():
    table = f"<w:tbl><w:tr><w:tc>{p('Hotel')}</w:tc><w:tc>{p('140 euros')}</w:tc></w:tr></w:tbl>"
    text, _ = read(word(p("Travel ", "policy") + table + p("कार्यालय 9 बजे खुलता है।")))
    assert text == "Travel policy\n\nHotel | 140 euros\n\nकार्यालय 9 बजे खुलता है।"


def test_other_zips_are_refused():
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as folder:
        folder.writestr("a.txt", "hello")
    for raw in (file.getvalue(), b"PK broken"):
        with pytest.raises(Unreadable):
            read(raw)


def test_an_empty_word_file_says_so():
    with pytest.raises(Unreadable):
        read(word(p("")))
