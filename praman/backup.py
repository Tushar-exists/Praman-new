"""Copies everything Praman keeps into one file, also while the server is running.

    uv run python -m praman.backup my-backup.db

To go back to it: stop the server, delete praman.db, praman.db-wal and praman.db-shm in the data
folder, put the copy there as praman.db, and start."""

import sys
from pathlib import Path

from .config import Config
from .store.db import copy


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    source, target = Config.from_env().data / "praman.db", Path(sys.argv[1])
    if not source.exists():
        sys.exit(f"There is no database at {source}.")
    if target.exists():
        sys.exit(f"{target} exists. Choose another name.")
    copy(source, target)
    print(f"Saved {target}, {target.stat().st_size / 1e6:.1f} MB.")


if __name__ == "__main__":
    main()
