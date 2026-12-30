"""Projects, documents, tests and the request log. One SQLite file and a folder per project."""

import hashlib
import json
import secrets
import shutil
import sqlite3
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from .index import Index
from .writer import TestQuestion

SCHEMA = """
create table if not exists projects (
  id text primary key, name text not null, key_hash text unique not null,
  read_only integer not null default 0, created real not null, used real not null);
create table if not exists documents (
  id text primary key, project text not null references projects on delete cascade,
  name text not null, passages integer not null, created real not null, unique (project, name));
create table if not exists tests (
  id integer primary key, project text not null references projects on delete cascade,
  question text not null, answer text, passage text, own integer not null default 0);
create table if not exists reports (
  project text primary key references projects on delete cascade,
  made real not null, body text not null);
create table if not exists requests (
  id text primary key, project text not null references projects on delete cascade,
  at real not null, question text not null, answer text, status text not null,
  ms real not null, verdict integer);
create index if not exists by_project on requests (project, at desc);
"""
KEEP_REQUESTS = 1000


class Store:
    # shortcut: SQLite and local files, so one server. Move to Postgres and object storage for more.
    def __init__(self, folder: Path, open_indexes: int = 20):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self._open: OrderedDict[str, Index] = OrderedDict()
        self._limit = open_indexes
        self._lock = threading.RLock()
        with self._db() as db:
            db.execute("pragma journal_mode=wal")
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.folder / "praman.db", timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("pragma foreign_keys=on")
        try:
            with db:
                yield db
        finally:
            db.close()

    def _all(self, sql: str, *values) -> list[dict]:
        with self._db() as db:
            return [dict(row) for row in db.execute(sql, values)]

    def _run(self, sql: str, *values) -> int:
        with self._db() as db:
            return db.execute(sql, values).rowcount

    def create(self, name: str, key: str | None = None, read_only: bool = False) -> tuple[str, str]:
        """The key is returned once. Only its hash is kept."""
        project, key = secrets.token_hex(8), key or f"pk_{secrets.token_urlsafe(24)}"
        now = time.time()
        self._run(
            "insert into projects values (?,?,?,?,?,?)",
            *(project, name, _hash(key), int(read_only), now, now),
        )
        return project, key

    def project(self, key: str) -> dict | None:
        found = self._all("select * from projects where key_hash=?", _hash(key))
        if not found:
            return None
        self._run("update projects set used=? where id=?", time.time(), found[0]["id"])
        return found[0]

    def delete(self, project: str) -> None:
        with self._lock:
            self._open.pop(project, None)
            shutil.rmtree(self.folder / project, ignore_errors=True)
            self._run("delete from projects where id=?", project)

    def make_room(self, most: int) -> None:
        """Deletes the projects that have been unused the longest."""
        old = "select id from projects where read_only=0 order by used desc limit -1 offset ?"
        for row in self._all(old, most):
            self.delete(row["id"])

    def index(self, project: str) -> Index:
        with self._lock:
            if project not in self._open:
                folder = self.folder / project
                self._open[project] = Index.load(folder) if folder.exists() else Index.empty()
                while len(self._open) > self._limit:
                    self._open.popitem(last=False)
            self._open.move_to_end(project)
            return self._open[project]

    def _save(self, project: str, index: Index) -> None:
        """Written beside the old one and swapped in, so a crash never leaves half an index."""
        folder, fresh = self.folder / project, self.folder / f"{project}.new"
        shutil.rmtree(fresh, ignore_errors=True)
        if index.passages:
            index.save(fresh)
        shutil.rmtree(folder, ignore_errors=True)
        if index.passages:
            fresh.rename(folder)
        self._open[project] = index

    def add_document(self, project: str, name: str, passages, embedder) -> str:
        with self._lock:
            index, document = self.index(project).without(name), secrets.token_hex(6)
            self._save(project, index.with_passages(passages, embedder))
            with self._db() as db:
                db.execute("delete from documents where project=? and name=?", (project, name))
                db.execute(
                    "insert into documents values (?,?,?,?,?)",
                    (document, project, name, len(passages), time.time()),
                )
        return document

    def delete_document(self, project: str, document: str) -> bool:
        with self._lock:
            found = self._all(
                "select name from documents where project=? and id=?", project, document
            )
            if found:
                self._save(project, self.index(project).without(found[0]["name"]))
                self._run("delete from documents where id=?", document)
        return bool(found)

    def documents(self, project: str) -> list[dict]:
        return self._all(
            "select id, name, passages, created from documents where project=? order by created",
            project,
        )

    def tests(self, project: str) -> list[dict]:
        return self._all(
            "select id, question, answer, passage, own from tests where project=? order by id",
            project,
        )

    def add_tests(self, project: str, tests: list[TestQuestion], own: bool) -> None:
        with self._db() as db:
            if not own:
                db.execute("delete from tests where project=? and own=0", (project,))
            db.executemany(
                "insert into tests (project, question, answer, passage, own) values (?,?,?,?,?)",
                [(project, *asdict(test).values(), int(own)) for test in tests],
            )

    def delete_test(self, project: str, test: int) -> bool:
        return bool(self._run("delete from tests where project=? and id=?", project, test))

    def report(self, project: str) -> dict | None:
        found = self._all("select made, body from reports where project=?", project)
        return {"made": found[0]["made"], **json.loads(found[0]["body"])} if found else None

    def save_report(self, project: str, report: dict) -> None:
        self._run(
            "insert or replace into reports values (?,?,?)",
            *(project, time.time(), json.dumps(report, ensure_ascii=False)),
        )

    def log(self, project: str, request: str, question: str, answer, status: str, ms: float):
        with self._db() as db:
            db.execute(
                "insert into requests values (?,?,?,?,?,?,?,null)",
                (request, project, time.time(), question, answer, status, ms),
            )
            db.execute(
                "delete from requests where id in (select id from requests where project=? "
                "order by at desc limit -1 offset ?)",
                (project, KEEP_REQUESTS),
            )

    def requests(self, project: str, limit: int = 100) -> list[dict]:
        return self._all(
            "select id, at, question, answer, status, ms, verdict from requests "
            "where project=? order by at desc limit ?",
            *(project, limit),
        )

    def judge(self, project: str, request: str, right: bool) -> bool:
        return bool(
            self._run(
                "update requests set verdict=? where project=? and id=?",
                *(int(right), project, request),
            )
        )


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()
