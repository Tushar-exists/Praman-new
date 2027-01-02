"""Keeps one folder of this computer searchable: `python -m praman ~/contracts`.

The folder is a project like any other, with a key of its own. New and changed files are read again,
and a file that is gone is deleted from the project. The folder itself is never changed. The key
stands in a file next to the database, so that the address you gave your AI tool works tomorrow."""

import json
import logging
import time
from pathlib import Path

from .engine import Engine
from .problem import BUSY, Problem

log = logging.getLogger("praman")

KINDS = {".pdf", ".docx", ".md", ".txt"}
SKIPPED = {"node_modules", "__pycache__"}  # and everything that starts with a dot
MOST_BYTES = 50_000_000
EVERY = 5  # seconds


class Folder:
    def __init__(self, engine: Engine, path: Path):
        self.path = path.expanduser().resolve()
        self._engine, self._place = engine, engine.config.data / "folders.json"
        saved = json.loads(self._place.read_text("utf-8")) if self._place.exists() else {}
        self._saved = saved.get(str(self.path), {"key": "", "files": {}})
        self.secret = self._saved["key"]
        key = engine.store.keys.find(self.secret) if self.secret else None
        if key:
            self._key_id = key["id"]
        else:  # the first time, or the project was deleted
            self._key_id, self.secret = engine.store.keys.create(self.path.name[:80] or "Folder")
            self._saved = {"key": self.secret, "files": {}}
            self._save()

    def sync(self) -> None:
        """Brings the project up to date with the folder."""
        there, known = self._files(), self._saved["files"]
        documents = self._engine.store.documents
        for name in [name for name in known if name not in there]:
            for document in documents.all(self._key_id):
                if document["name"] == name:
                    documents.delete(self._key_id, document["id"])
            del known[name]
            self._save()
            print(f"  removed  {name}", flush=True)
        for number, (name, mark) in enumerate(there.items(), 1):
            if known.get(name) == mark:
                continue
            try:
                orders = self._read(name, mark)
            except Problem as problem:
                if problem.status == BUSY:
                    return  # the next round tries again
                print(f"  left out  {name}: {problem.message}", flush=True)
            except OSError:
                continue  # it is being written, or gone again
            else:
                print(f"  ready  {name}  ({number} of {len(there)})", flush=True)
                if orders:
                    held = f"Not searched, because it looks like orders to an AI: {orders} passages"
                    print(f"         {held}. See Documents in the browser.", flush=True)
            known[name] = mark
            self._save()

    def _read(self, name: str, mark: list[int]) -> int:
        """Gives the number of parts that are held back."""
        if mark[1] > MOST_BYTES:
            raise Problem(413, f"It is larger than {MOST_BYTES // 1_000_000} MB.")
        raw = (self.path / name).read_bytes()
        return self._engine.add_document(self._key_id, name, raw)["orders"]

    def watch(self) -> None:
        while True:
            try:
                self.sync()
            except Exception:  # one odd moment must not end the watching
                log.exception("The folder could not be read. Trying again.")
            time.sleep(EVERY)

    def _files(self) -> dict[str, list[int]]:
        """Name and [time of change, size] of every file that Praman can read. Links are not
        followed, so nothing from outside the folder gets in."""
        found = {}
        for folder, inside, files in self.path.walk():
            inside[:] = [d for d in inside if d[0] != "." and d not in SKIPPED]
            for file in (folder / name for name in files):
                hidden = file.name[0] in ".~"  # "~$" is a file that Word has open
                if hidden or file.suffix.lower() not in KINDS or file.is_symlink():
                    continue
                try:
                    now = file.stat()
                except OSError:
                    continue
                name = file.relative_to(self.path).as_posix()
                found[name] = [now.st_mtime_ns, now.st_size]
        if not found and not self.path.is_dir():
            raise FileNotFoundError(self.path)  # a drive that is away is not an empty folder
        return dict(sorted(found.items()))

    def _save(self) -> None:
        """Another folder may use the same file, so only this one's part is replaced."""
        saved = json.loads(self._place.read_text("utf-8")) if self._place.exists() else {}
        saved[str(self.path)] = self._saved
        unfinished = self._place.with_suffix(".new")
        unfinished.touch(mode=0o600)  # it holds a key: for this user only
        unfinished.write_text(json.dumps(saved, ensure_ascii=False, indent=1), "utf-8")
        unfinished.replace(self._place)
