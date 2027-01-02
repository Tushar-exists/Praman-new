"""Each switch really changes which steps run."""

import json

import pytest

from praman import pipeline
from praman.search.fuse import K_TRUSTED, fuse
from praman.settings import Settings, Switches

QUESTION = {"question": "When was Tokyo Tower finished?"}
OFF = {"words": False, "meaning": False, "rerank": False, "second_look": False}


@pytest.fixture
def key(new_key, upload):
    key = new_key()
    # 41 passages: more than the reranker compares at first, so a second look has work to do.
    filler = " ".join(f"Finished item {i} " + "word " * 106 + "end." for i in range(41))
    upload(key, "guide.txt", f"Tokyo Tower was finished in 1958.\n\n{filler}")
    return key


@pytest.fixture
def ask(client, key):
    def send(switches, question=QUESTION):
        saved = client.post("/v1/settings", json=OFF | switches, headers=key)
        assert saved.status_code == 201, saved.text
        return client.post("/v1/ask", json=question, headers=key).json()

    return send


@pytest.mark.parametrize(
    ("switches", "words", "meaning", "batches", "steps"),
    [
        ({"words": True}, 1, 0, 0, {"words", "read"}),
        ({"meaning": True}, 0, 1, 0, {"meaning", "read"}),
        ({"words": True, "meaning": True}, 1, 1, 0, {"words", "meaning", "fuse", "read"}),
        ({"words": True, "rerank": True}, 1, 0, 1, {"words", "rerank", "read"}),
    ],
)
def test_only_the_switched_on_steps_run(
    ask, models, word_searches, switches, words, meaning, batches, steps
):
    reply = ask(switches)
    assert len(word_searches) == words
    assert models.embedder.questions == meaning
    assert len(models.reranker.batches) == batches
    assert set(reply["timings_ms"]) == steps
    assert reply["answer"] == "1958"


WEAK = {"question": "Who finished it?"}  # the stand-in reranker scores every passage 0


def test_second_look_compares_the_rest_only_when_the_first_try_is_weak(ask, models):
    both = {"meaning": True, "rerank": True, "second_look": True}
    assert "second_look" in ask(both)["skipped"]
    assert models.reranker.batches == [20]
    assert "second_look" in ask(both, WEAK)["timings_ms"]
    assert models.reranker.batches[1:] == [20, 21]


def test_reranking_leaves_less_to_read(ask):
    assert len(ask({"meaning": True})["sources"]) == 5
    reply = ask({"meaning": True, "rerank": True})
    assert len(reply["sources"]) == 3 and 0 < reply["confidence"] < 1


def test_without_second_look_a_weak_first_try_stays_as_it_is(ask, models):
    ask({"meaning": True, "rerank": True}, WEAK)
    assert models.reranker.batches == [20]


def test_compare_sets_how_many_passages_are_reranked(ask, models):
    ask({"meaning": True, "rerank": True, "compare": 10})
    assert models.reranker.batches == [10]


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"words": True, "second_look": True},
        {"words": True, "rerank": True, "compare": 9},
        {"words": True, "rerank": True, "compare": 51},
        {"words": True, "graph": True},  # there is no graph yet
        {"words": True, "limit": 10},  # there is no test run yet
        {"words": "yes"},
        {"words": True, "answer_above": 0},
    ],
)
def test_the_server_refuses_settings_that_break_the_rules(client, key, bad):
    assert client.post("/v1/settings", json=OFF | bad, headers=key).status_code == 422
    assert len(client.get("/v1/versions", headers=key).json()) == 1


def test_another_language_skips_word_search_and_says_so(ask, word_searches):
    reply = ask({"words": True, "meaning": True}, {"question": "東京タワーはいつ完成した"})
    assert reply["answer"] == "1958"
    assert "words" in reply["skipped"] and not word_searches


def test_word_search_alone_never_falls_back_to_meaning(ask, models):
    reply = ask({"words": True}, {"question": "東京タワーはいつ完成した"})
    assert (reply["status"], reply["reason"]) == ("refused", "search_skipped")
    assert models.embedder.questions == models.reader.calls == 0


def test_a_version_from_before_keeps_the_way_it_joined_and_judged(engine, monkeypatch):
    """Format 1 counts every list the same and has three signs. Format 2 is for new versions."""
    joined = []
    monkeypatch.setattr(
        pipeline, "fuse", lambda *lists, **more: joined.append(more) or fuse(*lists)
    )
    key_id, _ = engine.store.keys.create("Test")
    engine.add_document(key_id, "a.txt", b"Tokyo Tower was finished in 1958.")
    library = engine.library(key_id)
    found = [
        pipeline.ask(QUESTION["question"], library, Settings(format=number), engine.models)
        for number in (1, 2)
    ]
    assert joined == [{}, {"k": K_TRUSTED}]
    assert [len(result.signs[0]) for result in found] == [4, 5]
    assert [result.answer for result in found] == ["1958", "1958"]


def test_a_limit_needs_a_test_of_the_newer_format(engine):
    """The bar of a limit comes from a test run, so it must not mix two ways of judging."""
    key_id, _ = engine.store.keys.create("Test")
    engine.store.keys.save_settings(key_id, Settings(format=1))
    assert all(one["problem"].startswith("Save these") for one in engine.limits(key_id))
    engine.save_settings(key_id, Switches())
    assert all(one["problem"].startswith("Run a test") for one in engine.limits(key_id))


def test_a_version_with_the_search_that_was_taken_out_still_opens(engine):
    """0.3.0 saved one more switch. Without this, its keys could not be opened any more."""
    key_id, _ = engine.store.keys.create("Test")
    for searches, left in (
        ({"words": True, "meaning": False, "outline": True}, (True, False)),
        ({"words": False, "meaning": False, "outline": True}, (False, True)),
    ):
        saved = json.dumps(Settings().model_dump() | searches)
        engine.store.keys._db.run("update versions set settings=? where key_id=?", saved, key_id)
        settings = engine.store.keys.active(key_id)[1]
        assert (settings.words, settings.meaning) == left
    with pytest.raises(ValueError):
        Switches.model_validate({"outline": True})
