"""Reads the text of a PDF in a process of its own. A file made to hang the parser, or to fill the
memory, then ends that process and not the server."""

import io
import subprocess
import sys
import threading

SECONDS = 60
MEMORY = 1_500_000_000  # bytes. Only Linux can hold a process to it
_turns = threading.Semaphore(2)  # files that are read at once


class TooSlow(Exception):
    pass


def read_pdf(raw: bytes) -> str:
    """Raises a ValueError when the file is damaged or locked."""
    command = [sys.executable, "-I", __file__]
    with _turns:
        try:
            done = subprocess.run(  # noqa: S603 - no text of a visitor is in the command
                command, input=raw, capture_output=True, timeout=SECONDS
            )
        except subprocess.TimeoutExpired as error:  # by now the process is gone
            raise TooSlow from error
    if done.returncode:  # a broken PDF can fail in almost any way inside the parser
        raise ValueError("not readable")
    return done.stdout.decode("utf-8")


def _main() -> None:
    from pypdf import PdfReader

    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    pages = PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages
    text = "\n\n".join(page.extract_text() for page in pages)
    sys.stdout.buffer.write(text.encode("utf-8", "replace"))


if __name__ == "__main__":
    _main()
