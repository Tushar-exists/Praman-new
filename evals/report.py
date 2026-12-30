import argparse
import json
from pathlib import Path

import numpy as np

from evals.metrics import interval, recall_at, reciprocal_rank, token_f1
from praman.pipeline import fuse
from praman.score import ALLOWED, could_be

RIGHT_F1 = 0.5  # word overlap with the reference answer that counts as a right answer


def reranked(row: dict, count: int) -> list[str]:
    order = sorted(range(min(count, len(row["pool"]))), key=lambda i: -row["rerank"][i])
    return [row["pool"][i] for i in order]


def corrected(row: dict, weak_below: float) -> list[str]:
    weak = max(row["rerank"][:20], default=-np.inf) < weak_below
    return reranked(row, 100 if weak else 20)


def stages(weak_below: float) -> dict:
    return {
        "Meaning search (the usual first version)": lambda r: r["meaning"],
        "Word search (BM25)": lambda r: r["words"],
        "Hybrid, for every question": lambda r: fuse(r["words"], r["meaning"]),
        "Hybrid, but Hindi uses meaning only": lambda r: r["pool"],
        "+ rerank the top 20": lambda r: reranked(r, 20),
        "+ search wider when the top 20 look weak": lambda r: corrected(r, weak_below),
        "Rerank the top 100 every time": lambda r: reranked(r, 100),
    }


def read(row: dict, ranking: list[str]) -> tuple[str, float]:
    found = [row["reads"][p] for p in ranking[:5] if p in row["reads"]]
    return max(found, key=lambda span: span[1], default=("", -np.inf))


def outcome(row: dict, ranking: list[str], threshold: float) -> float:
    answer, confidence = read(row, ranking)
    answered = confidence >= threshold
    if row["group"] == "none":
        return float(not answered)
    return float(answered and token_f1(answer, row["answers"]) >= RIGHT_F1)


def balanced(rows: list[dict], score) -> float:
    groups = {row["group"] for row in rows}
    return float(np.mean([np.mean([score(r) for r in rows if r["group"] == g]) for g in groups]))


def tune(rows: list[dict]) -> tuple[float, float]:
    """Both settings come from the tuning articles only."""
    answerable = [r for r in rows if r["group"] != "none"]
    best = [max(r["rerank"][:20], default=-np.inf) for r in answerable]
    # Widen the search for the weakest fifth of questions, which caps the extra time.
    weak_below = round(float(np.quantile(best, 0.2)), 2)
    options = np.arange(-6, 14, 0.25)
    answer_above = max(
        options, key=lambda t: balanced(rows, lambda r: outcome(r, corrected(r, weak_below), t))
    )
    return weak_below, float(answer_above)


def dial(tuning: list[dict], test: list[dict], ranking) -> list[str]:
    """Sets the threshold on the tuning articles, then counts wrong answers on the others."""

    def scored(rows):
        for row in rows:
            answer, confidence = read(row, ranking(row))
            right = row["group"] != "none" and token_f1(answer, row["answers"]) >= RIGHT_F1
            yield confidence, right

    lines = []
    known, unseen = sorted(scored(tuning), reverse=True), list(scored(test))
    answerable = sum(row["group"] != "none" for row in test)
    for allowed in ALLOWED:
        threshold, bad = np.inf, 0
        for place, (confidence, right) in enumerate(known, 1):
            bad += not right
            if bad / place <= allowed:
                threshold = confidence
        given = [right for confidence, right in unseen if confidence >= threshold]
        wrong = given.count(False)
        lines.append(
            f"| {allowed:.0%} | {len(given)} | {wrong} ({wrong / max(1, len(given)):.0%}) "
            f"| {could_be(wrong, len(given)):.0%} | {given.count(True) / answerable:.0%} |"
        )
    return lines


def percent(values) -> str:
    low, high = interval(values)
    return f"{np.mean(values):.0%} ({low:.0%}–{high:.0%})"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scores", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.scores.read_text(encoding="utf-8").splitlines()]
    test = [r for r in rows if r["split"] == "test"]
    weak_below, answer_above = tune([r for r in rows if r["split"] == "tune"])
    print(f"Tuned: weak_below={weak_below}, answer_above={answer_above}\n")

    print("## Finding the right passage\n")
    print("| Step | English, first place | English, top 5 | Hindi, first place | Hindi, top 5 |")
    print("|---|---|---|---|---|")
    ladder = stages(weak_below)
    for name, rank in ladder.items():
        cells = []
        for group in ("en", "hi"):
            of = [(rank(r), r["passage_id"]) for r in test if r["group"] == group]
            cells += [percent([recall_at(x, gold, k) for x, gold in of]) for k in (1, 5)]
        print(f"| {name} | {' | '.join(cells)} |")

    print("\n## Paired change in reciprocal rank at 10\n")
    names = list(ladder)
    for before, after in ((0, 2), (2, 3), (3, 4), (4, 5), (5, 6)):
        for group in ("en", "hi"):
            of = [r for r in test if r["group"] == group]
            change = [
                reciprocal_rank(ladder[names[after]](r), r["passage_id"])
                - reciprocal_rank(ladder[names[before]](r), r["passage_id"])
                for r in of
            ]
            low, high = interval(change)
            print(
                f"- {group}: {names[after]} vs {names[before]}: "
                f"{np.mean(change):+.3f} ({low:+.3f} to {high:+.3f})"
            )

    print("\n## Whole system\n")
    print("| Version | English right | Hindi right | Unanswerable refused | Balanced |")
    print("|---|---|---|---|---|")
    final = ladder[names[5]]
    versions = {
        "First version, always answers": lambda r: outcome(r, r["meaning"], -np.inf),
        "Full search, always answers": lambda r: outcome(r, final(r), -np.inf),
        "Praman": lambda r: outcome(r, final(r), answer_above),
    }
    summary = {}
    for name, score in versions.items():
        cells = [percent([score(r) for r in test if r["group"] == g]) for g in ("en", "hi", "none")]
        summary[name] = balanced(test, score)
        print(f"| {name} | {' | '.join(cells)} | {summary[name]:.1%} |")

    answers = [(r, *read(r, final(r))) for r in test]
    given = [(r, a) for r, a, c in answers if c >= answer_above]
    right = [r["group"] != "none" and token_f1(a, r["answers"]) >= RIGHT_F1 for r, a in given]
    print(
        f"\nWhen Praman answers, it is right {percent(right)} of the time "
        f"({len(given)} answers to {len(test)} questions, a third of them unanswerable)."
    )
    everything = [
        r["group"] != "none" and token_f1(a, r["answers"]) >= RIGHT_F1 for r, a, _ in answers
    ]
    print(f"Without refusing, it would be right {percent(everything)} of the time.")

    print("\n## The dial, in English\n")
    print("| Wrong answers allowed | Answers given | Wrong | Could be up to | Answerable, right |")
    print("|---|---|---|---|---|")
    english = [r for r in rows if r["group"] != "hi"]
    halves = [[r for r in english if r["split"] == part] for part in ("tune", "test")]
    print("\n".join(dial(*halves, final)))

    print("\n## Time per question on a 4-core GitHub runner, no GPU\n")
    widened = [max(r["rerank"][:20], default=-np.inf) < weak_below for r in test]
    total = [
        sum(r["ms"][k] for k in ("words", "meaning", "rerank_20", "read_5"))
        + (r["ms"]["rerank_rest"] if w else 0)
        for r, w in zip(test, widened, strict=True)
    ]
    for step in ("words", "meaning", "rerank_20", "rerank_rest", "read_5"):
        p50, p95 = np.percentile([r["ms"][step] for r in test], [50, 95])
        print(f"- {step}: p50 {p50:.0f} ms, p95 {p95:.0f} ms")
    print(
        f"- whole question: p50 {np.percentile(total, 50):.0f} ms, "
        f"p95 {np.percentile(total, 95):.0f} ms, widened {np.mean(widened):.0%} of the time"
    )

    print("\n## Examples\n")
    for group in ("en", "hi", "none"):
        for r, a, c in [x for x in answers if x[0]["group"] == group][:12]:
            print(
                json.dumps(
                    [group, r["text"], a if c >= answer_above else None, round(c, 1), r["answers"]],
                    ensure_ascii=False,
                )
            )
    if args.json:
        args.json.write_text(json.dumps({"balanced": summary["Praman"]}))


if __name__ == "__main__":
    main()
