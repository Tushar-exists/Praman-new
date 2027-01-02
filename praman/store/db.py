"""The SQLite file and its tables. Everything a key owns goes when the key goes.

The file knows how many of the STEPS it has had. A newer Praman runs the missing ones at its first
start, after it has put a copy of the file next to it."""

import logging
import sqlite3
import threading
from contextlib import closing, contextmanager
from pathlib import Path

log = logging.getLogger("praman")

FIRST = """
create table if not exists keys (
  id text primary key, name text not null, secret_hash text unique not null,
  active_version integer not null default 1, read_only integer not null default 0,
  created real not null, used real not null);

create table if not exists versions (
  key_id text not null references keys on delete cascade, number integer not null,
  settings text not null, created real not null, primary key (key_id, number));

create table if not exists documents (
  id integer primary key autoincrement, key_id text not null references keys on delete cascade,
  name text not null, embedder text not null, trusted integer not null default 0,
  created real not null, unique (key_id, name));

create table if not exists passages (
  id integer primary key autoincrement,
  document_id integer not null references documents on delete cascade,
  text text not null, vector blob not null, is_order integer not null default 0,
  linked integer not null default 0);
create index if not exists passages_of on passages (document_id);

create table if not exists changes (
  id integer primary key autoincrement, key_id text not null references keys on delete cascade,
  at real not null, action text not null, name text not null);

create table if not exists requests (
  id text primary key, key_id text not null references keys on delete cascade, at real not null,
  version integer not null, question text not null, answer text, status text not null,
  trace text not null);
create index if not exists requests_of on requests (key_id, at desc);

create table if not exists replies (
  request_id text primary key references requests on delete cascade, reply text not null);

create table if not exists questions (
  id integer primary key autoincrement, key_id text not null references keys on delete cascade,
  question text not null, answer text, written_by text not null,
  used_to_choose integer not null default 0, created real not null);

create table if not exists runs (
  id integer primary key autoincrement, key_id text not null references keys on delete cascade,
  version integer not null, documents_state integer not null, created real not null);

create table if not exists outcomes (
  run_id integer not null references runs on delete cascade, question_id integer not null,
  question text not null, expected text, best text, score real, document text,
  outcome text not null, ms real not null, primary key (run_id, question_id));

create table if not exists suggestions (
  key_id text primary key references keys on delete cascade, documents_state integer not null,
  created real not null, results text not null);

create table if not exists things (
  id integer primary key autoincrement, key_id text not null references keys on delete cascade,
  name text not null, same_as text not null, unique (key_id, same_as));

create table if not exists links (
  passage_id integer not null references passages on delete cascade,
  source integer not null references things on delete cascade, relation text not null,
  target integer not null references things on delete cascade,
  primary key (passage_id, source, relation, target));
create index if not exists links_from on links (source);
create index if not exists links_to on links (target);
"""


# To change the tables, add a step at the end. Never edit a step that was released: some files have
# had it. Only add tables and columns, so the version before still runs on the changed file.
# Names in the graph that came only from a document that is gone. They go with it.
NAMES_LEFT = """delete from things where
  not exists (select 1 from links where source=things.id)
  and not exists (select 1 from links where target=things.id)"""

STEPS = [
    FIRST,
    # The whole text, to look up quotes. Empty for a file that was added before this step.
    "alter table documents add column whole text",
    # For outline search, which 0.3.0 had and 0.3.1 took out. Nothing uses these any more, but the
    # step was released, so it stays.
    """alter table passages add column section integer;
    create table sections (
      id integer primary key autoincrement,
      document_id integer not null references documents on delete cascade,
      path text not null, vector blob not null);
    create index sections_of on sections (document_id);""",
    NAMES_LEFT,  # earlier versions forgot to do this when a document was deleted
]


def copy(source: Path, target: Path) -> None:
    """A whole copy, also while the server is running."""
    with closing(sqlite3.connect(source)) as a, closing(sqlite3.connect(target)) as b:
        a.backup(b)


class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        self.lock = threading.RLock()  # held while documents change, so nobody reads half of one
        with self.open() as db:
            db.execute("pragma journal_mode=wal")
        self._update()

    def _update(self) -> None:
        had = self.number("pragma user_version")
        if 0 < had < len(STEPS):
            before = self._path.with_suffix(f".{had}.db")
            copy(self._path, before)
            log.info("Updating the database. The file as it was: %s", before)
        with self.open() as db:
            for number, step in enumerate(STEPS[had:], had + 1):
                db.executescript(f"begin; {step}; pragma user_version={number}; commit;")

    @contextmanager
    def open(self):
        """Everything inside one `with` is saved together, or not at all."""
        db = sqlite3.connect(self._path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("pragma foreign_keys=on")
        try:
            with db:
                yield db
        finally:
            db.close()

    def all(self, sql: str, *values) -> list[dict]:
        with self.open() as db:
            return [dict(row) for row in db.execute(sql, values)]

    def one(self, sql: str, *values) -> dict | None:
        rows = self.all(sql, *values)
        return rows[0] if rows else None

    def number(self, sql: str, *values) -> int:
        """The first column of the only row, and 0 for nothing."""
        with self.open() as db:
            return db.execute(sql, values).fetchone()[0] or 0

    def run(self, sql: str, *values) -> int:
        """Returns how many rows changed."""
        with self.open() as db:
            return db.execute(sql, values).rowcount
