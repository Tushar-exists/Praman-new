import time

import pytest

from evals.baseline import copied, outcome
from evals.development import Question, right_passages
from evals.recall import lost_at
from praman import evals
from praman.settings import Settings

TOWER = "Tokyo Tower was finished in 1958."
RIGHT = {"question": "When was Tokyo Tower finished?", "answer": "in 1958"}
WRONG = {"question": "When did Tokyo Tower open?", "answer": "1960"}
MISSED = {"question": "Is coffee free?", "answer": "Yes, it is"}
OUTSIDE = {"question": "Who runs the coffee bar?"}


def finish(client, key):
    """Waits for the running job, and returns it."""
    for _ in range(200):
        job = client.get("/v1/jobs", headers=key).json()[-1]
        if job["state"] not in ("waiting", "running"):
            return job
        time.sleep(0.02)
    raise TimeoutError


@pytest.fixture
def key(client, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    client.post("/v1/questions", json={"questions": [RIGHT, WRONG, MISSED, OUTSIDE]}, headers=key)
    return key


@pytest.fixture
def run(client, key):
    def start():
        assert client.post("/v1/runs", headers=key).status_code == 202
        assert finish(client, key)["state"] == "done"
        return client.get("/v1/runs", headers=key).json()

    return start


def test_every_question_ends_in_one_of_four_ways(client, key, run):
    [first] = run()["runs"]
    assert first["score"] == {"right": 1, "refused": 1, "not_answered": 1, "wrong": 1}
    rows = client.get(f"/v1/runs/{first['id']}", headers=key).json()
    assert [r["outcome"] for r in rows] == ["right", "wrong", "not_answered", "refused"]


def test_an_old_score_is_never_carried_over(client, key, run, upload):
    first = run()
    assert first["fresh"] == first["runs"][0]["id"]
    upload(key, "tower.md", "Tokyo Tower was finished long ago.")
    assert client.get("/v1/runs", headers=key).json()["fresh"] is None
    again = run()
    assert again["runs"][0]["score"]["right"] == 0 and len(again["runs"]) == 2
    client.post("/v1/settings", json={"rerank": False, "second_look": False}, headers=key)
    assert client.get("/v1/runs", headers=key).json()["fresh"] is None


def test_a_question_that_chose_something_never_counts(client, key, run):
    more = [
        {"question": f"When was Tokyo Tower number {i} finished?", "answer": "1958"}
        for i in range(8)
    ]
    client.post("/v1/questions", json={"questions": more}, headers=key)
    assert client.post("/v1/suggestion", headers=key).status_code == 202
    assert finish(client, key)["state"] == "done"
    results = client.get("/v1/suggestion", headers=key).json()["results"]
    assert results == sorted(results, key=lambda r: (-r["points"], r["ms"]))
    used = [q for q in client.get("/v1/questions", headers=key).json() if q["used_to_choose"]]
    assert len(used) == 7
    [last] = run()["runs"]
    assert (last["asked"], last["counted"]) == (12, 5)


def test_a_small_test_cannot_prove_a_limit(client, key, run):
    limits = client.get("/v1/limits", headers=key).json()
    assert all("Run a test" in limit["problem"] for limit in limits)
    run()
    refused = client.post("/v1/settings", json={"limit": 10}, headers=key)
    assert refused.status_code == 422 and "29" in refused.json()["detail"]


def test_a_big_enough_test_can(client, key, run):
    client.delete("/v1/questions/2", headers=key)
    many = [{"question": f"Tokyo Tower, question {i}?", "answer": "1958"} for i in range(60)]
    client.post("/v1/questions", json={"questions": many}, headers=key)
    run()
    assert client.post("/v1/settings", json={"limit": 10}, headers=key).json() == {"version": 2}
    settings = client.get("/v1/versions", headers=key).json()[0]["settings"]
    assert settings["limit"] == 10 and Settings().answer_above < settings["answer_above"] < 1
    assert client.get("/v1/runs", headers=key).json()["fresh"] is None


def test_the_upper_bound_matches_the_textbook():
    assert evals.answers_needed(10) == 29
    assert evals.highest_share(0, 29) <= 0.10 < evals.highest_share(0, 28)
    assert evals.highest_share(23, 170) == pytest.approx(0.186, abs=0.002)


def test_the_limit_is_checked_on_the_other_half():
    def rows(wrong, right):
        return [
            {"best": "a", "expected": e, "score": s}
            for e, s in [("a", 0.9)] * right + [("b", 0.7)] * wrong
        ]

    found = evals.find_limit(10, choose=rows(10, 30), check=rows(0, 30))
    assert found["answer_above"] == 0.9
    assert found["problem"] is None
    lucky = evals.find_limit(
        10,
        choose=rows(0, 30),
        check=rows(0, 20) + [{"best": "a", "expected": "b", "score": 0.9}] * 9,
    )
    assert "9 of 29" in lucky["problem"]


def test_a_limit_never_lets_unsure_answers_through():
    unsure = [{"best": "a", "expected": "a", "score": 0.3}] * 50
    assert evals.find_limit(20, choose=unsure, check=unsure)["answers"] == 0


@pytest.mark.parametrize(
    ("answer", "expected", "right"),
    [
        ("12 books", "12", True),
        ("20 days", "18 days", False),
        ("Maria Lindqvist", "Lindqvist", True),
        ("नियम", "नियम", True),
        ("the harbour", "Maria Lindqvist", False),
        ("Carnarvon, Australia, Manned Space Flight Network station", "Carnarvon, Australia", True),
    ],
)
def test_same_answer(answer, expected, right):
    assert evals.same(answer, expected) is right


def test_a_job_can_be_stopped_and_runs_alone(client, key, models):
    release = models.reader.block()
    client.post("/v1/runs", headers=key)
    assert client.post("/v1/runs", headers=key).status_code == 409
    job = client.get("/v1/jobs", headers=key).json()[-1]
    assert client.delete(f"/v1/jobs/{job['id']}", headers=key).status_code == 204
    release()
    assert finish(client, key)["state"] == "cancelled"
    assert client.get("/v1/runs", headers=key).json()["runs"] == []


def test_a_missed_answer_is_lost_at_the_first_step_that_dropped_it():
    """evals/recall.py says which step to work on, so it must not blame a later one."""

    def row(read=("other words",), **lists):
        return {"right_passages": [7], "answers": ["the Hornet"], "read": read, "lists": lists}

    hidden = {"right_passages": [], "answers": ["the Hornet"], "lists": {}}
    assert lost_at(hidden | {"held_back": True}) == "held back"
    assert lost_at(hidden | {"held_back": False}) == "passage unknown"
    short, long = {"final": [1, 2, 3]}, [1, 2, 3, 7]
    assert lost_at(row(fuse=[1, 2, 3], rerank=[1, 2, 3], **short)) == "never found"
    assert lost_at(row(fuse=long, rerank=[1, 2, 3], **short)) == "ranked too low"
    assert lost_at(row(fuse=long, rerank=long, **short)) == "sorted too low"
    assert lost_at(row(fuse=long, rerank=long, final=[7, 1, 2])) == "read wrongly"
    assert lost_at(row(("the Hornet",), fuse=long, rerank=long, final=[7, 1, 2])) == "not trusted"


def test_the_right_passage_is_the_one_where_the_words_are_the_answer():
    paragraph = "The crew rested for a day. Then the ship Hornet took the crew home."
    texts = ["The crew trained in Texas.", paragraph, "Hornet is also an insect."]
    asked = Question(0, "english", "Which ship took them home?", ("Hornet",))
    assert right_passages(asked, texts, {asked.question: [paragraph]}) == {1}


def test_plain_rag_is_scored_like_praman():
    assert outcome("NOT FOUND.", []) == "refused"
    assert outcome("NOT FOUND", ["1958"]) == "not answered"
    assert outcome("in 1958", ["1958"]) == "right"
    assert outcome("1958", []) == outcome("1960", ["1958"]) == "wrong"
    assert copied('"Tokyo  tower".', ["It is Tokyo Tower in Minato."])
    assert not copied("Osaka", ["It is Tokyo Tower in Minato."])
