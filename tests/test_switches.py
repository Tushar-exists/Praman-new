"""Each switch really changes which steps run."""

import pytest

QUESTION = {"question": "When was Tokyo Tower finished?"}
OFF = {"words": False, "meaning": False, "rerank": False, "second_look": False}


@pytest.fixture
def key(new_key, upload):
    key = new_key()
    # 41 passages: more than the reranker compares at first, so a second look has work to do.
    filler = " ".join(f"Finished item {i} " + "word " * 106 + "end." for i in range(40))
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
