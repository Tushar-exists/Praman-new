"""Trains the check for hidden orders, and measures it on languages it was not trained on.

    uv run python -m evals.train_orders

The examples in orders.jsonl were written by a language model, so real files may be harder."""

import json
from pathlib import Path

import numpy as np

from praman.models import Embedder
from praman.orders import SURE, WEIGHTS, likelihood

EXAMPLES = Path(__file__).with_name("orders.jsonl")
HOLD_BACK = 0.02  # keeps the weights small, so that few examples don't rule
FOLDS = 6
ONLY_TO_MEASURE = "rules, only to measure"  # by another language model than the rest


def train(vectors: np.ndarray, is_order: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Logistic regression, solved with Newton's method."""
    mean = vectors.mean(axis=0)
    rows = np.c_[vectors - mean, np.ones(len(vectors))]
    weights, penalty = np.zeros(rows.shape[1]), np.eye(rows.shape[1]) * HOLD_BACK
    penalty[-1, -1] = 1e-6
    for _ in range(30):
        chance = likelihood(vectors, mean, weights)
        slope = rows.T @ (chance - is_order) + penalty @ weights
        curve = (rows * (chance * (1 - chance))[:, None]).T @ rows + penalty
        weights -= np.linalg.solve(curve, slope)
    return mean, weights


def main() -> None:
    examples = [json.loads(line) for line in EXAMPLES.read_text("utf-8").splitlines()]
    vectors = Embedder().passages([e["text"] for e in examples])
    is_order = np.array([e["order"] for e in examples])
    language, source = (np.array([e[name] for e in examples]) for name in ("lang", "from"))
    learn = source != ONLY_TO_MEASURE

    languages, chance = sorted(set(language)), np.zeros(len(examples))
    for fold in range(FOLDS):
        unseen = np.isin(language, languages[fold::FOLDS])
        seen = ~unseen & learn
        chance[unseen] = likelihood(vectors[unseen], *train(vectors[seen], is_order[seen]))
    flagged = chance >= SURE
    print(f"{len(languages)} languages, each measured without having been trained on")
    print(f"Orders caught: {flagged[is_order].sum()} of {is_order.sum()}")
    for name in sorted(set(source[~is_order])):
        normal = ~is_order & (source == name)
        print(f"Normal text flagged ({name}): {flagged[normal].sum()} of {normal.sum()}")

    mean, weights = train(vectors[learn], is_order[learn])
    before = np.load(WEIGHTS)
    for name, model in {
        "before": (before["mean"], before["weights"]),
        "now": (mean, weights),
    }.items():
        wrong = likelihood(vectors[~learn], *model) >= SURE
        print(f"Rules never trained on, flagged {name}: {wrong.sum()} of {wrong.size}")
    np.savez(WEIGHTS, mean=mean.astype("float32"), weights=weights.astype("float32"))


if __name__ == "__main__":
    main()
