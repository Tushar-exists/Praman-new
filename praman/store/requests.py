"""What was asked, for the owner of the key: the answer, the version and the time of each step."""

import json
import time
from uuid import uuid4

from .db import Database

KEEP = 1000  # for each key


class Requests:
    def __init__(self, db: Database):
        self._db = db

    def add(self, key_id: str, question: str, reply: dict, models: dict) -> str:
        request = uuid4().hex
        trace = {name: reply[name] for name in ("reason", "timings_ms", "skipped")}
        with self._db.open() as db:
            db.execute(
                "insert into requests values (?,?,?,?,?,?,?,?)",
                (
                    *(request, key_id, time.time(), reply["version"], question),
                    *(reply["answer"], reply["status"], json.dumps(trace | {"models": models})),
                ),
            )
            db.execute(
                "insert into replies values (?,?)", (request, json.dumps(reply | {"id": request}))
            )
            db.execute(
                "delete from requests where id in (select id from requests where key_id=? "
                "order by at desc limit -1 offset ?)",
                (key_id, KEEP),
            )
        return request

    def reply(self, key_id: str, request: str) -> dict | None:
        row = self._db.one(
            "select reply from replies join requests on id=request_id where key_id=? and id=?",
            *(key_id, request),
        )
        return json.loads(row["reply"]) if row else None

    def latest(self, key_id: str, limit: int = 50) -> list[dict]:
        rows = self._db.all(
            "select id, at, version, question, answer, status, trace from requests "
            "where key_id=? order by at desc limit ?",
            *(key_id, limit),
        )
        return [row | {"trace": json.loads(row["trace"])} for row in rows]
