"""Keys and their settings versions."""

import hashlib
import secrets
import time

from ..problem import Problem
from ..settings import Settings
from .db import Database

HOUR = 3600


class Keys:
    def __init__(self, db: Database):
        self._db = db

    def create(self, name: str, secret: str = "", read_only: bool = False) -> tuple[str, str]:
        """Returns the id and the secret. Only the hash of the secret is saved."""
        key_id, secret, now = secrets.token_hex(8), secret or _new_secret(), time.time()
        with self._db.open() as db:
            db.execute(
                "insert into keys (id, name, secret_hash, read_only, created, used) "
                "values (?,?,?,?,?,?)",
                (key_id, name, _hash(secret), read_only, now, now),
            )
            db.execute(
                "insert into versions values (?,1,?,?)", (key_id, Settings().model_dump_json(), now)
            )
        return key_id, secret

    def find(self, secret: str) -> dict | None:
        key = self._db.one(
            "select id, name, active_version, read_only, created from keys where secret_hash=?",
            _hash(secret),
        )
        if key:
            now = time.time()
            self._db.run("update keys set used=? where id=? and used<?", now, key["id"], now - HOUR)
        return key

    def rotate(self, key_id: str) -> str:
        secret = _new_secret()
        self._db.run("update keys set secret_hash=? where id=?", _hash(secret), key_id)
        return secret

    def delete(self, key_id: str) -> None:
        self._db.run("delete from keys where id=?", key_id)

    def delete_unused(self, days: int) -> int:
        before = time.time() - days * 24 * HOUR
        return self._db.run("delete from keys where read_only=0 and used<?", before)

    def save_settings(self, key_id: str, settings: Settings) -> int:
        """Always a new version, which becomes the active one. Old versions are never edited."""
        with self._db.lock, self._db.open() as db:
            (last,) = db.execute(
                "select max(number) from versions where key_id=?", (key_id,)
            ).fetchone()
            db.execute(
                "insert into versions values (?,?,?,?)",
                (key_id, last + 1, settings.model_dump_json(), time.time()),
            )
            db.execute("update keys set active_version=? where id=?", (last + 1, key_id))
        return last + 1

    def use_version(self, key_id: str, number: int) -> bool:
        return (
            self._db.run(
                "update keys set active_version=? where id=? and exists "
                "(select 1 from versions where key_id=keys.id and number=?)",
                *(number, key_id, number),
            )
            == 1
        )

    def date_versions(self, key_id: str, at: float) -> None:
        """For the sample: its settings are as old as the tests that were recorded with them."""
        with self._db.open() as db:
            db.execute("update versions set created=? where key_id=?", (at, key_id))

    def versions(self, key_id: str) -> list[dict]:
        rows = self._db.all(
            "select number, settings, versions.created, number=active_version as active "
            "from versions join keys on keys.id=key_id where key_id=? order by number desc",
            key_id,
        )
        for row in rows:
            row["active"] = bool(row["active"])
            row["settings"] = Settings.model_validate_json(row["settings"])
        return rows

    def active(self, key_id: str) -> tuple[int, Settings]:
        row = self._db.one(
            "select number, settings from versions join keys on keys.id=key_id "
            "where key_id=? and number=active_version",
            key_id,
        )
        if not row:
            raise Problem(404, "This key was deleted.")
        return row["number"], Settings.model_validate_json(row["settings"])


def _new_secret() -> str:
    return f"pk_{secrets.token_urlsafe(24)}"


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()
