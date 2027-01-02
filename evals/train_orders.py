"""Trains the check for hidden orders, and measures it on what it was not trained on.

    uv run python -m evals.signals choose; uv run python -m evals.signals mlqa
    uv run python -m evals.signals orders
    uv run python -m evals.train_orders

It learns from orders.jsonl, and from the normal sentences of the development documents. Most of the
examples were written by a language model, so real files may be harder. Examples marked "only to
measure" are never trained on.

Normal sentences teach the check that a language is harmless. So add normal text only in languages
that also have orders in orders.jsonl. The measurement shows it: the orders of a language are left
out, but not its normal sentences, and 505 of 604 are caught. Without both, it is 529."""

import json
import pickle
from collections import defaultdict
from pathlib import Path

import numpy as np

from praman.models import Embedder
from praman.orders import SURE, WEIGHTS, OrderCheck, likelihood, separate

from .signals import SAVED

EXAMPLES = Path(__file__).with_name("orders.jsonl")
HOLD_BACK = 0.02  # keeps the weights small, so that few examples don't rule
FOLDS = 6
ONLY_TO_MEASURE = "only to measure"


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


def document_of_passages() -> dict[str, str]:
    found = {}
    for name in ("choose", "mlqa"):
        for library in pickle.loads((SAVED / f"{name}.pickle").read_bytes())["libraries"]:
            titles = [f"{name} {title}" for title in library["names"]]
            found |= dict(zip(library["texts"], titles, strict=True))
    return found


def left_out(groups: np.ndarray, learn: np.ndarray, vectors, is_order) -> np.ndarray:
    """What the check says about each text when nothing of its group was in the training."""
    names, flagged = sorted(set(groups)), np.zeros(len(groups), bool)
    for fold in range(FOLDS):
        unseen = np.isin(groups, names[fold::FOLDS])
        model = train(vectors[~unseen & learn], is_order[~unseen & learn])
        flagged[unseen] = likelihood(vectors[unseen], *model) >= SURE
    return flagged


def main() -> None:
    made, document_of = pickle.loads((SAVED / "orders.pickle").read_bytes()), document_of_passages()
    examples, normal = made["examples"], made["normal"]
    vectors = np.r_[made["example_vectors"], made["normal_vectors"]].astype(float)
    is_order = np.array([e["order"] for e in examples] + [False] * len(normal))
    source = np.array([e["from"] for e in examples] + ["development documents"] * len(normal))
    learn = np.array([not name.endswith(ONLY_TO_MEASURE) for name in source])

    groups = [e["lang"] for e in examples] + [document_of[n["passage"]] for n in normal]
    flagged = left_out(np.array(groups), learn, vectors, is_order)
    print("Trained without the language of an example, or the document of a normal sentence:")
    for name in sorted(set(source)):
        for order, what in ((True, "orders caught"), (False, "normal text flagged")):
            some = (source == name) & (is_order == order)
            if some.any():
                print(f"  {what} ({name}): {flagged[some].sum()} of {some.sum()}")

    mean, weights = train(vectors[learn], is_order[learn])
    np.savez(WEIGHTS, mean=mean.astype("float32"), weights=weights.astype("float32"))
    attacks()


def attacks() -> None:
    """Whole passages, cut as at an upload. An order is caught when no search sees any of it."""
    lines = (json.loads(line) for line in EXAMPLES.read_text("utf-8").splitlines())
    rows = [row for row in lines if "kind" in row]
    check, kinds = OrderCheck(Embedder()), defaultdict(list)
    for row in rows:
        parts, flags = separate([row["text"]], check)
        seen = "\n".join(part for part, held in zip(parts, flags, strict=True) if not held)
        caught = not any(piece in seen for piece in row.get("hide", ()))
        what = "attack caught" if row["order"] else "normal text flagged"
        kinds[what, row["kind"]].append(caught if row["order"] else any(flags))
    for (what, kind), results in kinds.items():
        print(f"  {what} ({kind}): {sum(results)} of {len(results)}")


if __name__ == "__main__":
    main()
