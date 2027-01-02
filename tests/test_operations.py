"""Running a server: backups, updates of the database, files that hang the parser, headers."""

import shutil
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import islice
from types import SimpleNamespace

import pytest

from evals.check import compare
from praman import backup, documents, pdf_file
from praman.routes import visitor
from praman.store import db

QUESTION = {"question": "When was the Tokyo Tower finished?"}
TOWER = "Tokyo Tower was finished in 1958."


def pdf(text: str) -> bytes:
    """The smallest PDF with one line of text."""
    line = f"BT /F 12 Tf 20 100 Td ({text}) Tj ET"
    parts = (
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R"
        "/Resources<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>",
        f"<</Length {len(line)}>>stream\n{line}\nendstream",
    )
    body = "".join(f"{n} 0 obj{part}endobj\n" for n, part in enumerate(parts, 1))
    return f"%PDF-1.4\n{body}trailer<</Root 1 0 R>>\nstartxref\n0\n%%EOF".encode()


def test_a_backup_brings_everything_back(server, tmp_path, monkeypatch):
    monkeypatch.setenv("PRAMAN_DATA", str(tmp_path))
    saved = tmp_path / "elsewhere" / "saved.db"
    saved.parent.mkdir()
    monkeypatch.setattr(sys, "argv", ["backup", str(saved)])
    with server() as client:
        secret = client.post("/v1/keys", json={"name": "Kept"}).json()["key"]
        key = {"Authorization": f"Bearer {secret}"}
        client.post("/v1/documents", params={"name": "a.md"}, content=TOWER, headers=key)
        backup.main()  # while the server runs
        client.delete("/v1/documents/1", headers=key)
    with pytest.raises(SystemExit):  # never writes over an older backup
        backup.main()
    for file in tmp_path.glob("praman.db*"):
        file.unlink()
    shutil.copy(saved, tmp_path / "praman.db")
    with server() as client:
        assert client.post("/v1/ask", json=QUESTION, headers=key).json()["answer"] == "1958"


def test_an_update_of_the_database_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "praman.db"
    old = db.Database(path)
    old.run("insert into keys (id, name, secret_hash, created, used) values ('a','A','h',1,1)")
    monkeypatch.setattr(db, "STEPS", [*db.STEPS, "alter table keys add column colour text"])
    new = db.Database(path)
    assert new.all("select name, colour from keys") == [{"name": "A", "colour": None}]
    assert new.number("pragma user_version") == len(db.STEPS)
    before = sqlite3.connect(tmp_path / f"praman.{len(db.STEPS) - 1}.db")
    assert before.execute("pragma user_version").fetchone() == (len(db.STEPS) - 1,)
    before.close()
    monkeypatch.undo()  # back to the version before, on the changed file
    assert db.Database(path).all("select name from keys") == [{"name": "A"}]


def test_an_update_that_fails_changes_nothing(tmp_path, monkeypatch):
    path = tmp_path / "praman.db"
    db.Database(path)
    broken = "alter table keys add column colour text; select nothing from nowhere"
    monkeypatch.setattr(db, "STEPS", [*db.STEPS, broken])
    with pytest.raises(sqlite3.OperationalError):
        db.Database(path)
    monkeypatch.undo()
    same = db.Database(path)
    assert same.number("pragma user_version") == len(db.STEPS)  # as it was before
    assert "colour" not in [row["name"] for row in same.all("pragma table_info(keys)")]


def test_a_pdf_is_read(client, new_key, upload):
    key = new_key()
    assert upload(key, "tower.pdf", pdf(TOWER)).status_code == 201
    assert client.post("/v1/ask", json=QUESTION, headers=key).json()["answer"] == "1958"


def test_a_pdf_that_hangs_the_parser_is_given_up(new_key, upload, monkeypatch):
    monkeypatch.setattr(pdf_file, "SECONDS", 0.001)
    reply = upload(new_key(), "slow.pdf", pdf(TOWER))
    assert reply.status_code == 422 and "too long" in reply.json()["detail"]


def test_the_browser_is_told_what_to_refuse(client):
    page = client.get("/v1/about").headers
    assert "default-src 'self'" in page["content-security-policy"]
    assert page["x-content-type-options"] == "nosniff"
    assert "content-security-policy" not in client.get("/docs").headers  # it needs a CDN


def test_the_gate_sees_wrong_answers_even_when_the_total_is_the_same():
    """Six silent questions became wrong. As "not handled right" nothing changed."""
    before = {str(n): "not_answered" for n in range(6)}
    now = dict.fromkeys(before, "wrong")
    assert compare("handled", before, now, {"not_answered", "wrong"}) == 1
    assert compare("wrong", before, now, {"wrong"}) < 0.05


def test_a_public_server_tidies_up_without_visitors(server, new_key):
    key = new_key()
    client = server(public=True)
    db_ = client.app.state.engine.store.keys._db
    db_.run("update keys set used=0")
    with client:
        until = time.time() + 5
        while db_.number("select count(*) from keys") and time.time() < until:
            time.sleep(0.02)
        assert client.get("/v1/key", headers=key).status_code == 401


def test_a_full_server_says_so_at_once(server, new_key, upload):
    key = new_key()
    upload(key, "tower.md", TOWER)
    client = server(waiting=1)
    with client.app.state.engine.room.enter():
        reply = client.post("/v1/ask", json=QUESTION, headers=key)
        assert reply.status_code == 503 and "Try again" in reply.json()["detail"]
    assert client.post("/v1/ask", json=QUESTION, headers=key).status_code == 200


def test_slow_files_leave_room_for_everything_else(server, new_key, monkeypatch):
    key, client, slow = new_key(), server(), threading.Event()
    monkeypatch.setattr(documents, "read_pdf", lambda raw: (slow.wait(20) and TOWER, []))

    def send(number):
        url = f"/v1/documents?name={number}.pdf"
        return client.post(url, content=b"%PDF", headers=key).status_code

    with client, ThreadPoolExecutor(45) as pool:
        sent = [pool.submit(send, number) for number in range(45)]  # the server has 40 threads
        try:
            turned_away = [f.result() for f in islice(as_completed(sent, timeout=10), 41)]
            assert set(turned_away) == {503}
            assert client.get("/v1/key", headers=key).status_code == 200
        finally:
            slow.set()
        assert sorted(f.result() for f in sent)[:4] == [201] * 4


def test_a_public_server_limits_uploads(server):
    client = server(public=True, uploads_per_hour=1)
    secret = client.post("/v1/keys", json={"name": "a"}).json()["key"]
    key = {"Authorization": f"Bearer {secret}"}
    sent = [client.post(f"/v1/documents?name={n}.md", content=TOWER, headers=key) for n in "ab"]
    assert [reply.status_code for reply in sent] == [201, 429]


def test_one_home_is_one_visitor():
    def of(host):
        return visitor(SimpleNamespace(client=SimpleNamespace(host=host)))

    assert of("2001:db8:1:2::3") == of("2001:db8:1:2:ffff::9") != of("2001:db8:1:3::3")
    assert of("203.0.113.5") != of("203.0.113.6")
