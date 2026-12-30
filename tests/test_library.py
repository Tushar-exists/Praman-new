from praman.index import Index
from praman.library import WORDS, read_document, split

from .fakes import PASSAGES, FakeEmbedder


def test_passages_end_at_sentences_in_english_and_hindi():
    text = (
        "One two three. " * 60
        + "\n\n"
        + "\u092f\u0939 \u090f\u0915 \u0935\u093e\u0915\u094d\u092f \u0939\u0948\u0964 " * 60
    )
    passages = split(text, "t")
    assert len(passages) > 2
    assert all(p.text[-1] in ".\u0964" for p in passages)
    assert all(len(p.text.split()) <= WORDS for p in passages)


def test_every_passage_has_its_own_place():
    places = Index.build(PASSAGES * 2, FakeEmbedder()).places()
    assert len(places) == 6 and all(len(p) == 3 for p in places)
    assert Index.empty().places() == []


def test_markdown_signs_are_left_out_of_the_text():
    text = read_document(b"# Leave\n\n- **18 days** a year\n- 6 * 2 half days\n")
    assert text == "Leave\n\n18 days a year\n6 * 2 half days\n"
