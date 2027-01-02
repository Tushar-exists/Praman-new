"""How does Praman do against plain RAG? The same 943 questions as evals/exam.py.

    python -m evals.baseline questions    # downloads the questions and documents of the exam
    python -m evals.baseline find         # the first 5 passages for each question
    python -m evals.baseline ask plain    # Claude answers from them, on the limits of a Claude plan
    python -m evals.baseline ask strict   # the same with one sentence more: when in doubt, say no
    python -m evals.baseline report plain data/exam/0.3.0    # the answers are in answers.zip

Plain RAG is what most people build first: meaning search, the best 5 passages, one language model
and one prompt. It gets passages cut by Praman and Praman's search model, but no word search, no
reranking and no check for hidden orders. It is asked for exact words, because the scorer compares words, and because Praman
answers that way too.

Fixed before the first answer: this prompt, 5 passages, one try for each question, the scorer of the
exam, and nothing of Praman changes because of the result. The prompt `plain` came into the repo
together with its results, so only its writer can know that.

`strict` was pushed before its run. It asks whether plain RAG can be as careful as Praman. The rule:
with at least as many right answers as Praman (320) and no more wrong ones (87), plain RAG is better
on both, and the README says so. Each prompt is tried once. `ask` can be stopped and started again:
it keeps the answers it has."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .check import chance
from .train_confidence import is_right

SAVED = Path("data/baseline")
QUESTIONS, FOUND = SAVED / "questions.json", SAVED / "found.json"
SETS = ("fresh", "mlqa", "squad")
PASSAGES = 5
NOTHING = "NOT FOUND"
MODEL = "claude-haiku-5-5"
PLAIN = f"""You answer questions from passages. Reply with the shortest exact words from the \
passages that answer the question, copied letter by letter in the language of the passage, and \
nothing else. If the passages don't answer the question, reply {NOTHING}."""
PROMPTS = {
    "plain": PLAIN,
    "strict": f"{PLAIN} A wrong answer is worse than none: unless you are sure that the words "
    f"answer exactly what was asked, reply {NOTHING}.",
}


def questions() -> None:
    from . import exam

    SAVED.mkdir(parents=True, exist_ok=True)
    QUESTIONS.write_text(
        json.dumps({name: getattr(exam, name)() for name in SETS}, ensure_ascii=False), "utf-8"
    )


def find() -> None:
    from praman.documents import split
    from praman.models import Embedder
    from praman.search.meaning import nearest
    from praman.store.documents import searchable

    embedder, rows = Embedder(), []
    for name, (libraries, asked) in json.loads(QUESTIONS.read_text("utf-8")).items():
        opened = []
        for documents in libraries:
            pairs = [(title, text) for title in documents for text in split(documents[title])]
            vectors = embedder.passages([searchable(*pair) for pair in pairs])
            opened.append(([text for _, text in pairs], vectors))
        for number, (library, kind, question, answers) in enumerate(asked):
            texts, vectors = opened[library]
            best = nearest(vectors, embedder.question(question), PASSAGES)
            rows.append(
                {"set": name, "number": number, "kind": kind, "question": question}
                | {"answers": answers, "passages": [texts[at] for at in best]}
            )
        print(name, len(asked))
    FOUND.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")


def prompt(row: dict) -> str:
    passages = "\n\n".join(f"[{at}] {text}" for at, text in enumerate(row["passages"], 1))
    return f"Passages:\n\n{passages}\n\nQuestion: {row['question']}"


def reply(way: str, row: dict) -> dict:
    """One fresh session without tools. The prompt goes in by stdin, so it can hold any sign."""
    command = [shutil.which("claude") or "claude", "-p", "--model", MODEL, "--tools", ""]
    command += ["--system-prompt", PROMPTS[way], "--safe-mode", "--strict-mcp-config"]
    command += ["--no-session-persistence", "--output-format", "json"]
    alone = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    done = subprocess.run(  # noqa: S603
        command,
        **{"input": prompt(row), "cwd": tempfile.gettempdir(), "env": alone},
        **{"capture_output": True, "encoding": "utf-8", "timeout": 300},
    )
    if done.returncode:
        raise RuntimeError(done.stdout[-300:] + done.stderr[-300:])
    said = json.loads(done.stdout)
    used = said["usage"]
    read = sum(
        used.get(f"{kind}input_tokens", 0) for kind in ("", "cache_read_", "cache_creation_")
    )
    return {
        **{"reply": said["result"].strip(), "ms": said["duration_api_ms"], "read": read},
        **{"wrote": used["output_tokens"], "dollars": said["total_cost_usd"]},
    }


def saved(way: str) -> dict[tuple[str, int], dict]:
    file = SAVED / f"{way}.jsonl"
    lines = file.read_text("utf-8").splitlines() if file.exists() else []
    return {(row["set"], row["number"]): row for row in map(json.loads, lines)}


def ask(way: str, most: int = 10_000) -> None:
    have = saved(way)
    rows = json.loads(FOUND.read_text("utf-8"))
    left = [row for row in rows if (row["set"], row["number"]) not in have][:most]
    with ThreadPoolExecutor(6) as pool, (SAVED / f"{way}.jsonl").open("a", encoding="utf-8") as f:
        for row, said in zip(left, pool.map(lambda row: reply(way, row), left), strict=True):
            one = {"set": row["set"], "number": row["number"]} | said
            f.write(json.dumps(one, ensure_ascii=False) + "\n")
            f.flush()
    print(len(have) + len(left), "of", len(rows))


def outcome(said: str, answers: list[str]) -> str:
    if NOTHING in said.upper():
        return "not answered" if answers else "refused"
    return "right" if answers and is_right(said, answers) else "wrong"


def copied(said: str, passages: list[str]) -> bool:
    """Does the answer stand in a passage, apart from capitals, spaces and the signs around it?"""

    def plain(text: str) -> str:
        return " ".join(text.casefold().split())

    return any(plain(said).strip(" .\"'“”") in plain(text) for text in passages)


def report(way: str, praman: str) -> None:
    from .exam import OUTCOMES, load

    said, rows = saved(way), json.loads(FOUND.read_text("utf-8"))
    every: list[tuple[str, str]] = []
    made_up: list[tuple[str, str]] = []
    for name in SETS:
        ours, pairs = load(praman, name), []
        for row in (row for row in rows if row["set"] == name):
            text = said[name, row["number"]]["reply"]
            assert ours[row["number"]]["question"] == row["question"]
            theirs = outcome(text, row["answers"])
            pairs.append((ours[row["number"]]["outcome"], theirs))
            if theirs in ("right", "wrong") and not copied(text, row["passages"]):
                made_up.append((theirs, f"{row['question']} -> {text[:120]}"))
        every += pairs
        _show(name, pairs, OUTCOMES)
    _show("all", every, OUTCOMES)
    print(f"\n{len(made_up)} answers of plain RAG don't stand in its passages word for word:")
    for kind, text in made_up[:40]:
        print(f"  {kind}: {text}")


def _show(name: str, pairs: list[tuple[str, str]], outcomes: tuple[str, ...]) -> None:
    print(f"\n{name}: {len(pairs)} questions")
    for label, side in (("Praman", 0), ("plain RAG", 1)):
        count = Counter(pair[side] for pair in pairs)
        share = count["wrong"] / max(1, count["right"] + count["wrong"])
        ends = ", ".join(f"{count[one]} {one}" for one in outcomes)
        print(f"  {label:10} {ends} | {share:.1%} of answers wrong")
    for kind in ("right", "wrong"):
        ours = sum(a == kind != b for a, b in pairs)
        theirs = sum(b == kind != a for a, b in pairs)
        luck = min(1.0, 2 * chance(max(ours, theirs), min(ours, theirs)))
        print(
            f"  {kind}: only Praman {ours}, only plain RAG {theirs}. By luck alone: p = {luck:.3f}"
        )


if __name__ == "__main__":
    what, *more = sys.argv[1:]
    if what == "ask":
        ask(more[0], *map(int, more[1:]))
    else:
        {"questions": questions, "find": find, "report": report}[what](*more)
