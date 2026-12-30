import sqlite3

TOWER = "Some history first 🗼. Tokyo Tower was finished in 1958."


def many(words):
    return " ".join(f"word{i}" for i in range(words))


QUESTION = {"question": "When was Tokyo Tower finished?"}


def test_the_answer_is_quoted_from_its_source(client, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    reply = client.post("/v1/ask", json=QUESTION, headers=key).json()
    proof = reply["proof"]
    source = reply["sources"][proof["source"] - 1]
    assert reply["status"] == "answered" and reply["version"] == 1
    assert source["document"] == "tower.md"
    assert reply["answer"] == "1958"
    assert proof["before"] + reply["answer"] + proof["after"] == source["text"]
    assert source["ranks"] == {"words": 1, "meaning": 1, "final": 1}


def test_refuses_without_proof(client, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    reply = client.post("/v1/ask", json={"question": "Is coffee free?"}, headers=key).json()
    assert (reply["status"], reply["answer"], reply["reason"]) == ("refused", None, "no_proof")


def test_an_older_version_can_be_used_again(client, new_key, upload, models):
    key = new_key()
    upload(key, "tower.md", TOWER)
    no_rerank = {"rerank": False, "second_look": False}
    assert client.post("/v1/settings", json=no_rerank, headers=key).json() == {"version": 2}
    assert client.post("/v1/ask", json=QUESTION, headers=key).json()["version"] == 2
    assert models.reranker.batches == []

    assert client.post("/v1/versions/1/use", headers=key).status_code == 200
    assert client.post("/v1/ask", json=QUESTION, headers=key).json()["version"] == 1
    assert len(models.reranker.batches) == 1
    assert client.post("/v1/versions/9/use", headers=key).status_code == 404
    versions = client.get("/v1/versions", headers=key).json()
    assert [(v["number"], v["active"]) for v in versions] == [(2, False), (1, True)]


def test_keys_never_see_each_other(client, new_key, upload):
    mine, other = new_key(), new_key()
    document = upload(mine, "tower.md", TOWER).json()["id"]
    assert client.get("/v1/documents", headers=other).json() == []
    assert client.delete(f"/v1/documents/{document}", headers=other).status_code == 404
    assert client.post("/v1/ask", json=QUESTION, headers=other).status_code == 409
    client.post("/v1/settings", json={"words": False}, headers=mine)
    assert client.post("/v1/versions/2/use", headers=other).status_code == 404
    assert client.get("/v1/documents").status_code == 401


def test_the_same_name_replaces_and_delete_removes(client, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    client.post("/v1/ask", json=QUESTION, headers=key)
    document = upload(key, "tower.md", "Tokyo Tower was finished long ago.").json()["id"]
    assert client.post("/v1/ask", json=QUESTION, headers=key).json()["status"] == "refused"
    assert len(client.get("/v1/documents", headers=key).json()) == 1
    assert client.delete(f"/v1/documents/{document}", headers=key).status_code == 204
    assert client.post("/v1/ask", json=QUESTION, headers=key).status_code == 409


def test_a_restart_loses_nothing(server, client, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    assert server().post("/v1/ask", json=QUESTION, headers=key).json()["answer"] == "1958"


def test_only_the_hash_of_a_key_is_stored(tmp_path, client, new_key):
    secret = new_key()["Authorization"].removeprefix("Bearer ")
    db = sqlite3.connect(tmp_path / "praman.db")
    assert secret not in "\n".join(db.iterdump())
    db.close()


def test_a_full_key_keeps_what_it_had(server, client, new_key, upload):
    key, small = new_key(), server(passages=2)
    upload(key, "tower.md", TOWER)
    long = small.post("/v1/documents?name=tower.md", content=many(300), headers=key)
    assert long.status_code == 413
    two = small.post("/v1/documents?name=b.md", content=many(200), headers=key)
    assert two.status_code == 413
    assert client.post("/v1/ask", json=QUESTION, headers=key).json()["answer"] == "1958"


def test_vectors_of_another_model_are_never_compared(client, new_key, upload, models):
    key = new_key()
    upload(key, "tower.md", TOWER)
    models.embedder.name = "newer"
    upload(key, "other.md", "Coffee is free.")
    reply = client.post("/v1/ask", json=QUESTION, headers=key).json()
    assert reply["answer"] == "1958" and "meaning" in reply["skipped"]


def test_unreadable_files_are_explained(client, new_key, upload):
    key = new_key()
    for raw in (b"", b"   ", b"\xff\xfe\x00", b"a\x00b", b"%PDF-1.7 broken"):
        reply = upload(key, "file", raw)
        assert reply.status_code == 422 and isinstance(reply.json()["detail"], str)
    assert client.get("/v1/documents", headers=key).json() == []
