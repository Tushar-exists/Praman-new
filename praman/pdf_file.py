"""Reads the text of a PDF in a process of its own. A file made to hang the parser, or to fill the
memory, then ends that process and not the server."""

import io
import json
import re
import subprocess
import sys
import threading

SECONDS = 30
MEMORY = 1_000_000_000  # bytes. Only Linux can hold a process to it
_turn = threading.Lock()  # one file at a time, so that the memory above is needed only once


class TooSlow(Exception):
    pass


def read_pdf(raw: bytes) -> tuple[str, list[tuple[int, int, str]]]:
    """The text, and its bookmarks as (start, level, words). Raises a ValueError when the file is
    damaged or locked."""
    command = [sys.executable, "-I", __file__]
    with _turn:
        try:
            done = subprocess.run(  # noqa: S603 - no text of a visitor is in the command
                command, input=raw, capture_output=True, timeout=SECONDS
            )
        except subprocess.TimeoutExpired as error:  # by now the process is gone
            raise TooSlow from error
    if done.returncode:  # a broken PDF can fail in almost any way inside the parser
        raise ValueError("not readable")
    text, headings = json.loads(done.stdout)
    return text, [tuple(heading) for heading in headings]


def _main() -> None:
    from pypdf import PdfReader

    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read()))
    pages = [page.extract_text() for page in reader.pages]
    try:
        headings = list(_headings(reader, pages))
    except Exception:  # broken bookmarks are no reason to refuse the text
        headings = []
    made = json.dumps(["\n\n".join(pages), headings], ensure_ascii=False)
    sys.stdout.buffer.write(made.encode("utf-8", "replace"))


def _headings(reader, pages: list[str]):
    """Each bookmark, at its words on its page. If they don't stand there, at its top."""
    starts = [0]
    for page in pages:
        starts.append(starts[-1] + len(page) + 2)
    last = 0
    for level, bookmark in _bookmarks(reader.outline, 1):
        number, words = reader.get_destination_page_number(bookmark), str(bookmark.title).split()
        if (
            number is None or not words or starts[number + 1] <= last
        ):  # not in the order of the text
            continue
        at = max(last, starts[number])
        line = r"^[\d. \t]*" + r"\s+".join(map(re.escape, words)) + r"[ \t]*$"
        found = re.search(line, pages[number][at - starts[number] :], re.MULTILINE)
        last = at + found.start() if found else at
        yield last, level, " ".join(words)


def _bookmarks(items, level: int):
    for item in items:
        if isinstance(item, list):
            yield from _bookmarks(item, level + 1)
        else:
            yield level, item


if __name__ == "__main__":
    _main()
