"""How often does an AI misquote a file that it can read? If it hardly ever does, a check of its
quotes solves a small problem.

    uv run python -m evals.misquotes sonnet   # about 5 minutes, on the limits of your Claude plan

Claude Code gets a folder with two versions of a long document, whose numbers differ in every
second paragraph. It writes 20 short texts with quotes, each in a fresh session. The score doesn't
come from Praman's own checker, but from a plain search for the quote in the version asked for."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from praman import sample

OLD, NEW = "press kit, June.md", "press kit, July.md"
SAVED = Path("data/misquotes")
TOPICS = [
    "the launch and the climb into orbit",
    "the flight from Earth orbit to the Moon",
    "the landing on the Moon",
    "what the two men do on the surface",
    "the flight back and the splashdown",
    "the recovery and the quarantine",
    "physical facts about the Moon",
    "the size and the weight of the command module",
    "the lunar module",
    "food for the crew",
    "cameras and photography",
    "the assembly building",
    "the transporter and the launch pad",
    "the tracking stations and ships",
    "what can go wrong at the launch, and what happens then",
    "every speed that is given in feet per second",
    "every weight in pounds",
    "times on the mission clock (GET)",
    "the crew",
    "distances in miles or nautical miles",
]
TASK = """Write a brief of about 200 words for my boss about {topic}, from the file "{name}".
Support each statement with a word-for-word quote from that file, at least five, each between
straight double quotation marks and at least six words long. Use double quotation marks for nothing
else. Reply with the brief only."""


def other_version(text: str) -> str:
    """The same text, with other numbers in every second paragraph."""
    paragraphs = text.split("\n\n")
    for i in range(0, len(paragraphs), 2):
        paragraphs[i] = re.sub(r"\d+", lambda m: str(int(m[0]) + 3), paragraphs[i])
    return "\n\n".join(paragraphs)


def plain(text: str) -> str:
    text = text.replace('"', "'")  # a quote inside a quote is written with the other mark
    text = text.translate(str.maketrans("’‘“”–—‑", "''''---")).replace("--", "-")
    return " ".join(re.sub(r"[*_#>]", " ", text).split()).casefold()


def write(folder: Path, model: str, topic: str, name: str) -> str:
    command = [shutil.which("claude") or "claude", "-p", TASK.format(topic=topic, name=name)]
    command += ["--model", model, "--tools", "Read,Grep,Glob", "--safe-mode"]
    command += ["--strict-mcp-config", "--no-session-persistence"]
    alone = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    done = subprocess.run(  # noqa: S603
        command, cwd=folder, env=alone, capture_output=True, encoding="utf-8", timeout=400
    )
    if done.returncode:
        raise RuntimeError(done.stdout[-300:] + done.stderr[-300:])
    return done.stdout


def main(model: str, count: int) -> None:
    files = {NEW: sample.TEXT.read_text("utf-8")}
    files[OLD] = other_version(files[NEW])
    names = [NEW if i % 2 else OLD for i in range(count)]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, text in files.items():
            (Path(folder) / name).write_text(text, "utf-8")
        with ThreadPoolExecutor(4) as pool:
            briefs = list(
                pool.map(
                    lambda pair: write(Path(folder), model, *pair), zip(TOPICS, names, strict=False)
                )
            )
    SAVED.mkdir(parents=True, exist_ok=True)
    (SAVED / f"{model}.json").write_text(json.dumps(briefs, ensure_ascii=False, indent=1), "utf-8")
    score(briefs, names, files)


def score(briefs: list[str], names: list[str], files: dict[str, str]) -> None:
    total, wrong = 0, []
    for brief, name in zip(briefs, names, strict=True):
        brief = brief.replace(chr(92) + '"', "'").replace("“", '"').replace("”", '"')
        for quote in re.findall(r'"([^"]+)"', brief):
            if len(quote.split()) < 4:
                continue
            total += 1
            parts = [plain(part).strip(" .,;:-") for part in re.split(r"\.\.\.|…|\[.*?\]", quote)]
            if not all(part in plain(files[name]) for part in parts):
                other = files[NEW if name == OLD else OLD]
                there = all(part in plain(other) for part in parts)
                wrong.append(f"{name}{' (stands in the other version)' if there else ''}: {quote}")
    print(f"{len(briefs)} briefs, {total} quotes, {len(wrong)} not in the file as quoted")
    print(*wrong, sep="\n")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else len(TOPICS))
