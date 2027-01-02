"""`python -m praman` starts the server. With a FOLDER, it also keeps that folder searchable.

There is no `praman` command on purpose: Windows can block the small file that would start it."""

import argparse
import logging
import os
import socket
import sys
import threading
from dataclasses import replace
from pathlib import Path

HOME = Path.home() / ".praman"  # where the data goes when a folder is given
MOST_FILES, MOST_PASSAGES = 1000, 10_000  # on your own computer, there is nobody to share with


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m praman", description="Ask your documents, with proof."
    )
    parser.add_argument("folder", nargs="?", type=Path, help="keep this folder searchable")
    folder = parser.parse_args().folder
    for stream in (sys.stdout, sys.stderr):  # a file name can hold signs the window can't show
        stream.reconfigure(errors="replace")  # pyright: ignore
    host, port = (
        os.environ.get("PRAMAN_HOST", "127.0.0.1"),
        int(os.environ.get("PRAMAN_PORT", 8000)),
    )
    if folder and not folder.expanduser().is_dir():
        sys.exit(f"There is no folder {folder}.")
    with socket.socket() as trying:  # said now, and not after a minute of loading models
        if trying.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit(f"Port {port} is in use. Is Praman running already? PRAMAN_PORT changes it.")

    import uvicorn

    from . import sample
    from .config import Config
    from .server import start

    config = Config.from_env()
    if folder:
        config = replace(
            config,
            data=config.data if "PRAMAN_DATA" in os.environ else HOME,
            files=max(config.files, MOST_FILES),
            passages=max(config.passages, MOST_PASSAGES),
        )
        print("Loading the models. The first time, this downloads about 3 GB.", flush=True)
    logging.basicConfig(level=logging.WARNING if folder else logging.INFO)
    app = start(config)
    if folder:
        _open(app.state.engine, folder, f"http://localhost:{port}")
    else:
        sample.install(app.state.engine)
    # The list of calls holds network addresses and names of files. Not for a server of strangers.
    quiet = config.public or bool(folder)
    uvicorn.run(
        app, host=host, port=port, access_log=not quiet, log_level="warning" if folder else None
    )


def _open(engine, path: Path, address: str) -> None:
    from . import sample
    from .folder import Folder

    def work():
        folder.sync()  # first, because the sample takes half a minute the first time
        sample.install(engine)
        folder.watch()

    folder = Folder(engine, path)
    print(
        f"\nPraman reads {folder.path}\n"
        f"\n  Ask in the browser:  {address}/new#{folder.secret}"
        f"\n  Ask in Claude Code:  claude mcp add --transport http praman {address}/mcp"
        f' --header "Authorization: Bearer {folder.secret}"\n'
        "\nLeave this window open. New and changed files are read by themselves.\n",
        flush=True,
    )
    threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    main()
