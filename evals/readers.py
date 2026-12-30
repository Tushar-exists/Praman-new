"""Compares models for the last step: given passages, answer in their exact words or refuse.

Every reader sees the same questions and passages, once with the right passage and once with the
five that search found. Search results come from the last Evals run, so only reading is repeated.
"""

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

import numpy as np

from evals.metrics import token_f1
from evals.report import RIGHT_F1, corrected, percent
from praman.data import download, load_passages

WEAK_BELOW = 0.65
SPANS = {
    "xlm-r-base": "deepset/xlm-roberta-base-squad2",
    "xlm-r-large": "deepset/xlm-roberta-large-squad2",
}
PER_GROUP = {"tune": {"en": 100, "none": 100, "hi": 40}, "test": {"en": 200, "none": 200, "hi": 80}}
PROMPT = """Answer the question by copying the shortest exact words from one of the passages.
Copy them letter for letter, even if the question is in another language. Write nothing else.
If the passages do not answer exactly what is asked, reply NOT FOUND."""


class Quoter:
    """A small language model behind llama.cpp's server. What it says counts only if it is there."""

    def __init__(self, url: str = "http://127.0.0.1:8080/v1/chat/completions"):
        self.url = url

    def __call__(self, question: str, texts: list[str]) -> tuple[str, float]:
        numbered = "\n\n".join(f"Passage {n}: {t}" for n, t in enumerate(texts, 1))
        body = {
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": f"{numbered}\n\nQuestion: {question} /no_think"},
            ],
            "chat_template_kwargs": {"enable_thinking": False},
            "temperature": 0,
            "max_tokens": 60,
            "logprobs": True,
        }
        request = urllib.request.Request(
            self.url, json.dumps(body).encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=600) as response:
            choice = json.load(response)["choices"][0]
        said = re.sub(r"<think>.*?</think>", "", choice["message"]["content"], flags=re.S)
        said = said.strip().strip("\"'“”").rstrip(".").strip()
        chances = [t["logprob"] for t in choice["logprobs"]["content"]]
        if "NOT FOUND" in said.upper() or not any(plain(said) in plain(t) for t in texts):
            return "", -99.0
        return said, float(np.mean(chances)) if chances else -99.0


class Spanner:
    def __init__(self, name: str):
        from praman.models import Reader

        self.reader = Reader(name)

    def __call__(self, question: str, texts: list[str]) -> tuple[str, float]:
        spans = self.reader.read(question, texts)
        best = max(range(len(spans)), key=lambda i: spans[i].confidence)
        return texts[best][spans[best].start : spans[best].end].strip(), spans[best].confidence


def plain(text: str) -> str:
    return " ".join(text.lower().split())


def pick(rows: list[dict]) -> list[dict]:
    chosen = []
    for split, groups in PER_GROUP.items():
        for group, count in groups.items():
            chosen += [r for r in rows if (r["split"], r["group"]) == (split, group)][:count]
    return chosen


def collect(args) -> None:
    texts = {p.id: p.text for p in load_passages(download(Path("data/raw")))}
    rows = pick([json.loads(line) for line in args.scores.read_text("utf-8").splitlines()])
    reader = Quoter() if args.reader not in SPANS else Spanner(SPANS[args.reader])
    with args.out.open("w", encoding="utf-8") as file:
        for row in rows[args.shard :: args.shards]:
            found = corrected(row, WEAK_BELOW)[:5]
            for given, ids in (("right passage", [row["passage_id"]]), ("search", found)):
                start = time.perf_counter()
                answer, confidence = reader(row["text"], [texts[i] for i in ids])
                kept = {k: row[k] for k in ("id", "split", "group", "text", "answers")}
                ms = round((time.perf_counter() - start) * 1000)
                line = {"reader": args.reader, "given": given, "answer": answer, "ms": ms}
                file.write(json.dumps(kept | line | {"confidence": confidence}) + "\n")
                file.flush()


def outcome(row: dict, threshold: float) -> str:
    answered = bool(row["answer"]) and row["confidence"] >= threshold
    if row["group"] == "none":
        return "false answer" if answered else "refused"
    if not answered:
        return "missed"
    return "right" if token_f1(row["answer"], row["answers"]) >= RIGHT_F1 else "wrong"


def tune(rows: list[dict]) -> float:
    """Right is +1, wrong is -1, silence is 0, as in the product."""
    worth = {"right": 1, "wrong": -1, "false answer": -1}
    options = [-98.0, *sorted({r["confidence"] for r in rows if r["answer"]})]
    return max(options, key=lambda t: sum(worth.get(outcome(r, t), 0) for r in rows))


def most_answered(rows: list[dict], allowed: float) -> tuple[float, float]:
    """The largest share of questions answered while at most `allowed` of the answers are wrong."""
    answers = sorted((r for r in rows if r["answer"]), key=lambda r: -r["confidence"])
    best, bad = 0, 0
    for n, row in enumerate(answers, 1):
        bad += outcome(row, -98.0) in ("wrong", "false answer")
        if bad / n <= allowed:
            best = n
    return best / len(rows), sum(outcome(r, -98.0) == "right" for r in answers[:best]) / max(
        1, sum(r["group"] != "none" for r in rows)
    )


def report(args) -> None:
    rows = [json.loads(line) for line in args.scores.read_text("utf-8").splitlines()]
    for given in ("right passage", "search"):
        print(f"\n## Given {given}\n")
        print(
            "| Reader | English right | Hindi right | Refused when it should "
            "| Right when it answers | Answerable questions right, at most 10% wrong | p50 |"
        )
        print("|---|---|---|---|---|---|---|")
        for name in sorted({r["reader"] for r in rows}):
            mine = [r for r in rows if (r["reader"], r["given"]) == (name, given)]
            threshold = tune([r for r in mine if r["split"] == "tune" and r["group"] != "hi"])
            test = [r for r in mine if r["split"] == "test"]
            of = {
                g: [outcome(r, threshold) for r in test if r["group"] == g]
                for g in ("en", "hi", "none")
            }
            said = [o for o in of["en"] + of["none"] if o not in ("missed", "refused")]
            cells = [
                percent([o == "right" for o in of["en"]]),
                percent([o == "right" for o in of["hi"]]),
                percent([o == "refused" for o in of["none"]]),
                percent([o == "right" for o in said]),
                f"{most_answered([r for r in test if r['group'] != 'hi'], 0.1)[1]:.0%}",
                f"{np.median([r['ms'] for r in test]) / 1000:.1f} s",
            ]
            print(f"| {name} | {' | '.join(cells)} |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scores", type=Path)
    parser.add_argument("--reader")
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("read.jsonl"))
    arguments = parser.parse_args()
    (collect if arguments.reader else report)(arguments)
