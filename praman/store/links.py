"""The knowledge graph: things, and the links between them. Every link knows its passage."""

from ..search.graph import same_as
from .db import Database

_MINE = "from passages join documents on documents.id=document_id where key_id=?"


class Links:
    def __init__(self, db: Database):
        self._db = db

    def unread(self, key_id: str) -> list[dict]:
        """Passages that no language model has read yet. A new document brings only its own."""
        return self._db.all(
            f"select passages.id, name, text {_MINE} and linked=0 and (is_order=0 or trusted=1) "
            "order by passages.id",
            key_id,
        )

    def save(self, key_id: str, passages: list[int], links: list[tuple[int, str, str, str]]):
        """(passage, thing, relation, thing) links, and which passages were read for them."""
        with self._db.lock, self._db.open() as db:
            # A document can be deleted while the language model reads it.
            alive = {row["id"] for row in db.execute(f"select passages.id {_MINE}", (key_id,))}
            for passage, source, relation, target in links:
                if passage in alive:
                    ends = [self._thing(db, key_id, name) for name in (source, target)]
                    db.execute(
                        "insert or ignore into links values (?,?,?,?)",
                        (passage, ends[0], relation, ends[1]),
                    )
            db.executemany("update passages set linked=1 where id=?", [(p,) for p in passages])

    def _thing(self, db, key_id: str, name: str) -> int:
        """Names that differ only in case, marks or spaces are the same thing."""
        mine = (key_id, same_as(name))
        db.execute(
            "insert or ignore into things (key_id, name, same_as) values (?,?,?)",
            (key_id, name, mine[1]),
        )
        return db.execute("select id from things where key_id=? and same_as=?", mine).fetchone()[0]

    def size(self, key_id: str) -> dict:
        return {
            "things": self._db.number(
                "select count(*) from things where key_id=? and (id in (select source from "
                "links) or id in (select target from links))",
                key_id,
            ),
            "links": self._db.number(
                "select count(*) from links join passages on passages.id=passage_id "
                "join documents on documents.id=document_id where key_id=?",
                key_id,
            ),
        }

    def around(self, key_id: str, search: str, most: int) -> dict:
        """The things with the most links, or those whose name holds `search`, and the links
        between the ones shown."""
        things = self._db.all(
            # Two counts, because each can use an index. One join would read every project's links.
            "select id, name, (select count(*) from links where source=things.id) + "
            "(select count(*) from links where target=things.id) as links from things "
            "where key_id=? and instr(same_as, ?) and links > 0 order by links desc, name limit ?",
            *(key_id, same_as(search), most),
        )
        shown = [thing["id"] for thing in things]
        marks = ",".join("?" * len(shown))
        links = self._db.all(
            f"select distinct source, relation, target from links "
            f"where source in ({marks}) and target in ({marks})",
            *(*shown, *shown),
        )
        return {"things": things, "links": links}

    def of_thing(self, key_id: str, thing: int) -> list[dict]:
        return self._db.all(
            "select a.id as source_id, a.name as source, relation, b.id as target_id, "
            "b.name as target, documents.name as document, text from links "
            "join things a on a.id=source join things b on b.id=target "
            "join passages on passages.id=passage_id join documents on documents.id=document_id "
            "where a.key_id=? and documents.key_id=? and ? in (source, target) order by a.name",
            *(key_id, key_id, thing),
        )
