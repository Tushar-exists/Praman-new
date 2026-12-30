import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from praman.engine import Engine
from praman.server import add_routes
from praman.store import Store

from .fakes import FakeWriter, make_praman

TEXT = "Our metro pass costs 2002 rupees.\n\nChai is free on Fridays."


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)


@pytest.fixture
def client(store):
    return TestClient(add_routes(FastAPI(), Engine(make_praman(), FakeWriter()), store))


@pytest.fixture
def mine(client):
    key = client.post("/v1/projects", json={"name": "Mine"}).json()["key"]
    client.headers["Authorization"] = f"Bearer {key}"
    client.post("/v1/documents?name=policy.txt", content=TEXT.encode())
    return client


def test_answers_with_its_quote(mine):
    reply = mine.post("/v1/ask", json={"question": "What does the metro pass cost?"}).json()
    source = reply["sources"][reply["quoted_from"] - 1]
    start, end = reply["quote"]
    assert reply["status"] == "answered"
    assert source["text"][start:end] == reply["answer"] == "2002"


def test_refusal_is_a_normal_reply(mine):
    reply = mine.post("/v1/ask", json={"question": "Who invented chai?"})
    assert reply.status_code == 200
    assert reply.json()["status"] == "refused"
    assert reply.json()["answer"] is reply.json()["quote"] is None


def test_written_style_cites_its_source(mine):
    ask = {"question": "What does the metro pass cost?", "style": "written"}
    assert "[1]" in mine.post("/v1/ask", json=ask).json()["answer"]


def test_every_call_needs_a_key(client):
    assert client.get("/v1/project").status_code == 401
    client.headers["Authorization"] = "Bearer pk_wrong"
    assert client.post("/v1/ask", json={"question": "Anything?"}).status_code == 401


def test_one_project_cannot_see_another(mine, client):
    document = mine.get("/v1/project").json()["documents"][0]["id"]
    other = client.post("/v1/projects", json={"name": "Other"}).json()["key"]
    client.headers["Authorization"] = f"Bearer {other}"
    assert client.get("/v1/project").json()["documents"] == []
    assert client.delete(f"/v1/documents/{document}").status_code == 404
    assert client.post("/v1/ask", json={"question": "Metro?"}).status_code == 409


def test_the_sample_is_read_only(client, store):
    store.create("Sample", "sample", read_only=True)
    client.headers["Authorization"] = "Bearer sample"
    assert client.get("/v1/project").json()["read_only"]
    assert client.post("/v1/documents", content=b"hello").status_code == 403
    assert client.delete("/v1/project").status_code == 403


def test_a_deleted_document_is_no_longer_an_answer(mine):
    document = mine.get("/v1/project").json()["documents"][0]["id"]
    assert mine.delete(f"/v1/documents/{document}").status_code == 204
    assert mine.post("/v1/ask", json={"question": "Metro pass?"}).status_code == 409


def test_the_server_log_leaves_the_question_out(mine, caplog):
    caplog.set_level(logging.INFO, "praman")
    mine.post("/v1/ask", json={"question": "Is Ramesh in debt?"})
    assert "status=" in caplog.text
    assert "Ramesh" not in caplog.text


def test_the_owner_sees_and_judges_requests(mine):
    mine.post("/v1/ask", json={"question": "What does the metro pass cost?"})
    [request] = mine.get("/v1/requests").json()
    assert request["answer"] == "2002" and request["verdict"] is None
    assert mine.post(f"/v1/requests/{request['id']}/verdict", json={"right": True}).is_success
    assert mine.get("/v1/requests").json()[0]["verdict"] == 1


def test_upload_problems_are_explained(mine):
    def problem(content):
        return mine.post("/v1/documents", content=content).json()["detail"]

    assert "PDF" in problem(b"\xff\xfe\x00")
    assert "damaged" in problem(b"%PDF-1.7 broken")
    assert "no text" in problem(b"  ")
    assert mine.post("/v1/documents", content=b"a" * 5_000_001).status_code == 413


def test_the_report_changes_how_questions_are_answered(mine):
    assert mine.post("/v1/report").status_code == 409
    for n in range(8):
        test = {"question": f"What does metro pass number {n} cost?", "answer": "2002"}
        mine.post("/v1/tests", json=test)
    report = mine.post("/v1/report").json()
    assert report["score"]["wrong"] == 0 and report["score"]["right"] > 0
    reply = mine.post("/v1/ask", json={"question": "What does the metro pass cost?"}).json()
    assert reply["method"] == report["method"]
    turned = mine.patch("/v1/report", json={"allowed": 0.05}).json()
    assert (
        turned["allowed"] == 0.05 and turned["items"] and mine.get("/v1/project").json()["report"]
    )
    assert mine.patch("/v1/report", json={"allowed": 0.5}).status_code == 422


def test_calls_are_limited(mine):
    codes = {mine.get("/v1/project").status_code for _ in range(70)}
    assert codes == {200, 429}
