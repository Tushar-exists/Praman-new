"""Test questions, test runs and suggestions."""

import json
import time
from dataclasses import asdict

from ..evals import OUTCOMES, Attempt
from .db import Database


class Tests:
    def __init__(self, db: Database):
        self._db = db

    def add(self, key_id: str, questions: list[tuple[str, str | None]], written_by: str) -> None:
        """(question, expected answer) pairs. No answer means that the documents don't have it."""
        with self._db.open() as db:
            db.executemany(
                "insert into questions (key_id, question, answer, written_by, created) "
                "values (?,?,?,?,?)",
                [(key_id, q, a, written_by, time.time()) for q, a in questions],
            )

    def questions(self, key_id: str) -> list[dict]:
        return self._db.all(
            "select id, question, answer, written_by, used_to_choose from questions "
            "where key_id=? order by id",
            key_id,
        )

    def delete(self, key_id: str, question: int) -> bool:
        return self._db.run("delete from questions where key_id=? and id=?", key_id, question) == 1

    def mark_used(self, key_id: str, questions: list[int]) -> None:
        """From now on these never count in a score: something was chosen with them."""
        with self._db.open() as db:
            db.executemany(
                "update questions set used_to_choose=1 where key_id=? and id=?",
                [(key_id, question) for question in questions],
            )

    def save_run(
        self, key_id: str, version: int, state: int, attempts: list[Attempt], at: float = 0
    ) -> int:
        with self._db.open() as db:
            run = db.execute(
                "insert into runs (key_id, version, documents_state, created) values (?,?,?,?)",
                (key_id, version, state, at or time.time()),
            ).lastrowid
            fields = list(asdict(attempts[0]))
            db.executemany(
                f"insert into outcomes (run_id, {', '.join(fields)}) "
                f"values (?{', ?' * len(fields)})",
                [(run, *asdict(attempt).values()) for attempt in attempts],
            )
        return run or 0

    def runs(self, key_id: str) -> list[dict]:
        """Every run with its score. Questions that chose something are left out of the score."""
        counts = ", ".join(f"sum(outcome='{name}' and {_COUNTS}) as {name}" for name in OUTCOMES)
        rows = self._db.all(
            f"select runs.id, version, documents_state, runs.created, {counts}, "
            f"count(*) as asked, sum({_COUNTS}) as counted, avg(ms) as ms "
            "from runs join outcomes on run_id=runs.id left join questions on "
            "questions.id=question_id where runs.key_id=? group by runs.id order by runs.id desc",
            key_id,
        )
        return [_with_score(row) for row in rows]

    def outcomes(self, key_id: str, run: int) -> list[dict]:
        return self._db.all(
            "select question_id, outcomes.question, expected, best, score, document, outcome, ms, "
            f"{_COUNTS} as counts from outcomes join runs on runs.id=run_id "
            "left join questions on questions.id=question_id "
            "where runs.key_id=? and run_id=? order by question_id",
            *(key_id, run),
        )

    def save_suggestion(self, key_id: str, state: int, results: list[dict]) -> None:
        self._db.run(
            "insert or replace into suggestions values (?,?,?,?)",
            *(key_id, state, time.time(), json.dumps(results)),
        )

    def suggestion(self, key_id: str) -> dict | None:
        row = self._db.one(
            "select documents_state, created, results from suggestions where key_id=?", key_id
        )
        return row and row | {"results": json.loads(row["results"])}


_COUNTS = "coalesce(used_to_choose, 0)=0"


def _with_score(row: dict) -> dict:
    score = {name: row.pop(name) for name in OUTCOMES}
    return row | {"ms": round(row["ms"]), "score": score}
