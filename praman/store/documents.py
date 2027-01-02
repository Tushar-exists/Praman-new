"""Documents and their passages, and the copy in memory that is searched."""

import time
from collections import OrderedDict
from itertools import groupby
from pathlib import Path

import numpy as np

from ..library import Library
from ..problem import Problem
from ..quotes import Text
from ..search.graph import Graph
from ..search.outline import Outline
from ..search.words import WordIndex
from .db import NAMES_LEFT, Database

OPEN_LIBRARIES = 20  # kept in memory, the most recently used ones


class Documents:
    def __init__(self, db: Database, most_files: int, most_passages: int):
        self._db, self._most_files, self._most_passages = db, most_files, most_passages
        self._open: OrderedDict[str, Library] = OrderedDict()

    def add(
        self,
        key_id: str,
        name: str,
        whole: str,
        texts: list[str],
        held_back: list[bool],
        paths: list[tuple[str, ...]],
        embedder,
    ) -> dict:
        """Replaces the document of the same name, if there is one. `paths` holds the headings above
        each passage. Passages in a row with the same headings are one section."""
        # The slow part comes first, so that nobody waits for the lock while a model works.
        rows = [(path, len(list(same))) for path, same in groupby(paths)]
        titles = [" > ".join(path) for path, _ in rows]
        made = embedder.passages([searchable(name, text) for text in [*texts, *titles]])
        vectors = [vector.astype("float32").tobytes() for vector in made]
        with self._db.lock, self._db.open() as db:
            mine = (key_id, name)
            replaced = db.execute("delete from documents where key_id=? and name=?", mine).rowcount
            files, passages = db.execute(
                "select count(distinct documents.id), count(passages.id) from documents "
                "left join passages on document_id=documents.id where key_id=?",
                (key_id,),
            ).fetchone()
            if files >= self._most_files:
                raise Problem(413, f"A key holds up to {self._most_files} files.")
            if passages + len(texts) > self._most_passages:
                raise Problem(
                    413,
                    f"A key holds up to {self._most_passages} passages. This file has "
                    f"{len(texts)}, and {passages} are in use.",
                )
            document = db.execute(
                "insert into documents (key_id, name, embedder, created, whole) values (?,?,?,?,?)",
                (key_id, name, embedder.name, time.time(), whole),
            ).lastrowid
            section_of = []
            for title, vector, (_, size) in zip(titles, vectors[len(texts) :], rows, strict=True):
                section = None
                if title:
                    section = db.execute(
                        "insert into sections (document_id, path, vector) values (?,?,?)",
                        (document, title, vector),
                    ).lastrowid
                section_of += [section] * size
            db.executemany(
                "insert into passages (document_id, text, vector, is_order, section) "
                "values (?,?,?,?,?)",
                [
                    (document, *passage)
                    for passage in zip(
                        *(texts, vectors[: len(texts)], map(bool, held_back), section_of),
                        strict=True,
                    )
                ],
            )
            self._changed(db, key_id, "replaced" if replaced else "added", name)
        return {"id": document, "name": name, "passages": len(texts), "orders": sum(held_back)}

    def delete(self, key_id: str, document: int) -> bool:
        with self._db.lock, self._db.open() as db:
            row = db.execute(
                "delete from documents where key_id=? and id=? returning name", (key_id, document)
            ).fetchone()
            if row:
                self._changed(db, key_id, "deleted", row["name"])
        return bool(row)

    def trust(self, key_id: str, document: int) -> bool:
        """The owner has read the passages that looked like orders, and wants them searched."""
        with self._db.lock, self._db.open() as db:
            row = db.execute(
                "update documents set trusted=1 where key_id=? and id=? returning name",
                (key_id, document),
            ).fetchone()
            if row:
                self._changed(db, key_id, "trusted", row["name"])
        return bool(row)

    def _changed(self, db, key_id: str, action: str, name: str) -> None:
        db.execute(
            "insert into changes (key_id, at, action, name) values (?,?,?,?)",
            (key_id, time.time(), action, name),
        )
        db.execute(f"{NAMES_LEFT} and key_id=?", (key_id,))
        self.forget(key_id)

    def forget(self, key_id: str) -> None:
        """The next question reads the library from the database again."""
        with self._db.lock:
            self._open.pop(key_id, None)

    def all(self, key_id: str) -> list[dict]:
        return self._db.all(
            "select documents.id, name, created, trusted, count(*) as passages, "
            "sum(is_order) as orders, count(distinct section) as sections "
            "from documents join passages on document_id=documents.id "
            "where key_id=? group by documents.id order by documents.id",
            key_id,
        )

    def orders(self, key_id: str, document: int) -> list[str]:
        rows = self._db.all(
            "select text from passages join documents on documents.id=document_id "
            "where key_id=? and document_id=? and is_order=1",
            *(key_id, document),
        )
        return [row["text"] for row in rows]

    def held_back(self, key_id: str) -> list[dict]:
        """Which documents have passages that no search sees, so that a refusal can say so."""
        return self._db.all(
            "select documents.id, name as document, count(*) as passages from documents "
            "join passages on document_id=documents.id "
            "where key_id=? and is_order=1 and trusted=0 group by documents.id",
            key_id,
        )

    def whole(self, key_id: str) -> list[Text]:
        """Every document as one text, with the parts that no reader may see."""
        found = []
        for document in self._db.all("select * from documents where key_id=? order by id", key_id):
            passages = self._db.all(
                "select text, is_order from passages where document_id=? order by id",
                document["id"],
            )
            held_back = [p["text"] for p in passages if p["is_order"] and not document["trusted"]]
            text = document["whole"] and Text(document["name"], document["whole"], held_back)
            if not text or not text.knows_hidden:  # then only what may be seen
                rest = [p["text"] for p in passages if p["text"] not in held_back]
                text = Text(document["name"], "\n\n".join(rest), [])
            found.append(text)
        return found

    def changes(self, key_id: str) -> list[dict]:
        return self._db.all(
            "select id, at, action, name from changes where key_id=? order by id desc limit 200",
            key_id,
        )

    def state(self, key_id: str) -> int:
        """A number that grows with every change, so a test run can say what it was made with."""
        return self._db.number("select max(id) from changes where key_id=?", key_id)

    def library(self, key_id: str, embedder_name: str) -> Library:
        with self._db.lock:
            if key_id not in self._open:
                self._open[key_id] = self._load(key_id, embedder_name)
                if len(self._open) > OPEN_LIBRARIES:
                    self._open.popitem(last=False)
            self._open.move_to_end(key_id)
            return self._open[key_id]

    def _load(self, key_id: str, embedder_name: str) -> Library:
        rows = self._db.all(
            "select passages.id, name, embedder, text, vector, section from passages "
            "join documents on documents.id=document_id "
            "where key_id=? and (is_order=0 or trusted=1) order by passages.id",
            key_id,
        )
        position = {row["id"]: i for i, row in enumerate(rows)}
        links = self._db.all(
            "select passage_id, source, target from links "
            "join passages on passages.id=passage_id join documents on documents.id=document_id "
            "where key_id=?",
            key_id,
        )
        things = self._db.all("select id, name from things where key_id=?", key_id)
        titles = self._db.all(
            "select sections.id, vector from sections join documents on documents.id=document_id "
            "where key_id=?",
            key_id,
        )
        same_model = all(row["embedder"] == embedder_name for row in rows)
        vectors = [np.frombuffer(row["vector"], dtype="float32") for row in rows]
        return Library(
            documents=[row["name"] for row in rows],
            texts=[row["text"] for row in rows],
            vectors=np.array(vectors) if same_model else None,
            words=WordIndex([searchable(row["name"], row["text"]) for row in rows]),
            graph=Graph(
                {thing["id"]: thing["name"] for thing in things},
                [
                    (link["source"], link["target"], position[link["passage_id"]])
                    for link in links
                    if link["passage_id"] in position
                ],
            ),
            outline=Outline(
                [row["section"] for row in rows],
                {row["id"]: np.frombuffer(row["vector"], dtype="float32") for row in titles},
            ),
        )


def searchable(name: str, text: str) -> str:
    """The file name often says what a passage is about, so both searches see it too."""
    return f"{Path(name).stem}. {text}"
