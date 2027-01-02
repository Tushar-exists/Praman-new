"""Headings: which ones stand above a passage, and the search that uses them."""

import io
import sqlite3
import zipfile

import numpy as np
import pytest
from pypdf import PdfWriter

from praman import pdf_file
from praman.documents import read, split
from praman.evals import combinations
from praman.headings import paths
from praman.search.outline import MOST, Outline
from praman.store import db

from .test_operations import pdf
from .test_word_file import W

OUTLINE = {"words": False, "meaning": False, "outline": True, "rerank": False, "second_look": False}
GUIDE = """# Towers

## Tokyo

It was finished in 1958.

## Coffee

The bar is on the second floor.
"""


def above(text, headings=()):
    passages = split(text)
    return dict(zip(passages, paths(text, passages, list(headings)), strict=True))


def test_a_passage_knows_every_heading_above_it():
    text = (
        "Before.\n\n# A\n\nOne.\n\n## B\n\nTwo.\n\n### C\n\nThree.\n\n## D\n\nFour.\n\n# E\n\nFive."
    )
    assert list(above(text).values()) == [
        (),
        ("A",),
        ("A", "B"),
        ("A", "B", "C"),
        ("A", "D"),
        ("E",),
    ]


def test_levels_that_jump_or_start_too_deep_do_no_harm():
    text = "### Deep\n\nOne.\n\n# Top\n\nTwo.\n\n#### Jump\n\nThree.\n\n## Back\n\nFour."
    assert list(above(text).values()) == [("Deep",), ("Top",), ("Top", "Jump"), ("Top", "Back")]


def test_headings_in_a_row_belong_to_the_text_below_them():
    text = "# A very long title of a handbook\n\n## Leave\n\n5 days."
    assert list(above(text).values()) == [("A very long title of a handbook", "Leave")]


def test_numbers_show_the_level_in_a_text_without_signs():
    text = "1 Work\n\nOne.\n\n1.2 Leave\n\nTwo.\n\nNote\n\nThree.\n\n2. Pay\n\nFour."
    assert list(above(text).values()) == [
        ("1 Work",),
        ("1 Work", "1.2 Leave"),
        ("1 Work", "1.2 Leave", "Note"),
        ("2. Pay",),
    ]


@pytest.mark.parametrize(
    ("text", "last"),
    [
        ("# 就業規則\n\n## 休\n暇\n\n年に\n20日です。", ("就業規則", "休")),
        ("# नियम\n\n## छुट्टी\n\nसाल में २० दिन।", ("नियम", "छुट्टी")),
        ("१ नियम\n\nएक।\n\n१.२ छुट्टी\n\nसाल में २० दिन।", ("१ नियम", "१.२ छुट्टी")),
        ("# القواعد\n\n## الإجازة\n\nعشرون يوما.", ("القواعد", "الإجازة")),
    ],
)
def test_any_script(text, last):
    assert list(above(text).values())[-1] == last


def test_every_passage_of_a_long_section_has_its_path():
    text = "# A\n\n" + "Word number one is here. " * 3 + " ".join(f"Line {i}." for i in range(400))
    found = above(text + "\n\n# B\n\n**Bold** end.")
    assert len(found) > 4
    assert set(list(found.values())[:-1]) == {("A",)} and list(found.values())[-1] == ("B",)


def test_an_empty_heading_is_no_heading():
    assert set(above("# \n\n#  \n\n## **Real**\n\nOne.").values()) == {("Real",)}


def test_a_text_without_headings_has_no_paths():
    assert set(above("One line that ends.\n\nAnother one.").values()) == {()}


def test_an_enormous_heading_is_kept_short():
    [path, *_] = above("# " + "word " * 5000 + "\n\nEnd.").values()
    assert len(path[0]) == 200


def word(body: str, styles: str) -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as folder:
        folder.writestr("word/document.xml", f"<w:document {W}>{body}</w:document>")
        folder.writestr("word/styles.xml", f"<w:styles {W}>{styles}</w:styles>")
    return file.getvalue()


def styled(text: str, style: str) -> str:
    return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'


def test_word_says_which_paragraphs_are_headings():
    """The id of a style is translated, its name and its level are not."""
    styles = (
        '<w:style w:styleId="berschrift1"><w:name w:val="heading 1"/></w:style>'
        '<w:style w:styleId="Eigene"><w:name w:val="Mine"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr>'
        '</w:style><w:style w:styleId="Child"><w:basedOn w:val="Eigene"/></w:style>'
        '<w:style w:styleId="Loop"><w:basedOn w:val="Loop"/></w:style>'
    )
    body = (
        styled("Arbeit", "berschrift1")
        + styled("Urlaub", "Child")
        + styled("20 Tage.", "Loop")
        + styled("Lohn", "Eigene")
        + styled("Am Monatsende.", "Nowhere")
    )
    text, headings = read(word(body, styles))
    assert list(above(text, headings).values()) == [("Arbeit", "Urlaub"), ("Arbeit", "Lohn")]


def test_a_pdf_names_its_headings_in_bookmarks():
    file, out = PdfWriter(), io.BytesIO()
    for line in ("Work", "Nothing here", "Some text"):
        file.append(io.BytesIO(pdf(line)), import_outline=False)
    work = file.add_outline_item(title="Work", page_number=0)
    file.add_outline_item(title="Leave", page_number=2, parent=work)
    file.write(out)
    text, headings = pdf_file.read_pdf(out.getvalue())
    assert headings == [(0, 1, "Work"), (text.index("Some"), 2, "Leave")]


def test_a_pdf_passage_belongs_to_the_heading_with_most_of_its_text():
    text = "The end.\nLeave\nEvery year has 20 days of it, and they can be moved."
    assert above(text, [(9, 1, "Leave")]) == {" ".join(text.split()): ("Leave",)}


def test_a_heading_can_decide_between_sections_that_say_the_same():
    vectors = np.array([[1, 0], [1, 0], [0, 1]], dtype="float32")
    titles = {7: np.array([0, 1], "float32"), 8: np.array([1, 0], "float32")}
    found = Outline([7, 8, None], titles).search(vectors, np.array([1, 0], "float32"), 10)
    assert found == [1, 0, 2]


def test_a_long_section_does_not_fill_the_list():
    vectors, title = np.ones((10, 1), "float32"), np.ones(1, "float32")
    found = Outline([1] * 9 + [2], {1: title, 2: title / 2}).search(vectors, title, 10)
    assert found == [0, 1, 2, 9] and MOST == 3


@pytest.fixture
def key(new_key, upload):
    key = new_key()
    assert upload(key, "guide.md", GUIDE).status_code == 201
    return key


def ask(client, key, question="When was Tokyo Tower finished?"):
    return client.post("/v1/ask", json={"question": question}, headers=key).json()


def test_the_switch_runs_the_search(client, key, models, word_searches):
    assert client.post("/v1/settings", json=OUTLINE, headers=key).status_code == 201
    reply = ask(client, key)
    assert set(reply["timings_ms"]) == {"outline", "read"} and not word_searches
    assert reply["answer"] == "1958" and reply["sources"][0]["ranks"]["outline"] == 1
    client.post("/v1/settings", json=OUTLINE | {"meaning": True}, headers=key)
    before = models.embedder.questions
    assert set(ask(client, key)["timings_ms"]) == {"meaning", "outline", "fuse", "read"}
    assert models.embedder.questions == before + 1  # one vector serves both
    client.post("/v1/settings", json={}, headers=key)
    assert "outline" not in ask(client, key)["timings_ms"]


def test_documents_without_headings_cannot_turn_it_on(client, new_key, upload):
    key = new_key()
    upload(key, "plain.txt", "Tokyo Tower was finished in 1958.")
    assert client.get("/v1/documents", headers=key).json()[0]["sections"] == 0
    refused = client.post("/v1/settings", json=OUTLINE, headers=key)
    assert refused.status_code == 422 and "upload them again" in refused.json()["detail"]


def test_it_says_so_when_the_last_headings_are_gone(client, key, upload):
    assert client.get("/v1/documents", headers=key).json()[0]["sections"] == 2
    client.post("/v1/settings", json=OUTLINE, headers=key)
    upload(key, "guide.md", "Tokyo Tower was finished in 1958.")  # replaces it
    reply = ask(client, key)
    assert reply["reason"] == "search_skipped" and "headings" in reply["skipped"]["outline"]


def test_a_database_from_before_has_no_outline_until_the_file_comes_again(
    server, tmp_path, monkeypatch
):
    monkeypatch.setattr(db, "STEPS", db.STEPS[:2])
    db.Database(tmp_path / "praman.db")
    monkeypatch.undo()
    with server() as client:  # adds the missing step
        made = client.post("/v1/keys", json={"name": "Old"}).json()
        key = {"Authorization": f"Bearer {made['key']}"}
        file = sqlite3.connect(tmp_path / "praman.db")
        with file:  # as the version before wrote it
            file.execute(
                "insert into documents (key_id, name, embedder, created, whole) values (?,?,?,1,?)",
                (made["id"], "guide.md", "fake", GUIDE),
            )
            vector = np.array([1, 0, 0], "float32").tobytes()
            file.execute(
                "insert into passages (document_id, text, vector) values (1,?,?)",
                ("Tokyo\nIt was finished in 1958.", vector),
            )
        file.close()
        assert ask(client, key)["answer"] == "1958"
        assert client.post("/v1/settings", json=OUTLINE, headers=key).status_code == 422
        client.post("/v1/documents", params={"name": "guide.md"}, content=GUIDE, headers=key)
        assert client.post("/v1/settings", json=OUTLINE, headers=key).status_code == 201


def test_it_is_suggested_only_when_it_can_work(client, key, upload):
    engine = client.app.state.engine
    key_id = client.get("/v1/key", headers=key).json()["id"]
    assert "Both and outline, reranked" in combinations(engine.library(key_id))
    upload(key, "guide.md", "No headings in this one.")
    assert "Both and outline, reranked" not in combinations(engine.library(key_id))
