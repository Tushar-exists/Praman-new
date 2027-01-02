"""Which models find the right passage, above all across languages? Only for choosing: it uses the
development half to choose with, so its numbers are no score.

    uv run --with psutil python -m evals.compare_models search intfloat/multilingual-e5-base
    uv run --with psutil python -m evals.compare_models rerank BAAI/bge-reranker-v2-m3

`search` counts how often the right passage is among the first 3, 20 and 50 after rank fusion.
`rerank` lets a reranker sort the first 20 of an embedder, and counts it among the first 1 and 3."""

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import psutil  # pyright: ignore[reportMissingModuleSource, reportMissingImports]

from praman import models
from praman.documents import split
from praman.search.fuse import fuse
from praman.search.meaning import nearest
from praman.search.rerank import rerank
from praman.search.words import WordIndex

from .development import LANGUAGES, SQUAD, XQUAD, _download, halves

SAVED = Path("data/compare")
CANDIDATES = {  # commit, text before a question, text before a passage, how a text becomes a vector
    models.EMBEDDER: (models.REVISIONS[models.EMBEDDER], "query: ", "passage: ", "mean"),
    "intfloat/multilingual-e5-base": (
        *("d128750597153bb5987e10b1c3493a34e5a4502a", "query: ", "passage: ", "mean"),
    ),
    "ibm-granite/granite-embedding-97m-multilingual-r2": (
        *("d0638e6c9b1f30388df3fd3187951b547c422883", "", "", "first"),
    ),
    "BAAI/bge-m3": ("5617a9f61b028005a4858fdac845db406aefb181", "", "", "first"),
}
RERANKERS = {
    models.RERANKER: models.REVISIONS[models.RERANKER],
    "Horizon-Labs/multilingual-reranker-small": "d25aacd48e4999fbef5c8c6fa3e8e7ee1ac6a67e",
    "Horizon-Labs/multilingual-reranker-base": "8f98c340c0d901011172d38837f07738872057e0",
    "BAAI/bge-reranker-v2-m3": "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e",
}

# Praman's own conversion gives no numbers for a shorter text in a batch of these (ModernBERT), so
# they run from the file that their authors converted.
SHIPPED = {
    "ibm-granite/granite-embedding-97m-multilingual-r2": "onnx/model.onnx",
    "Horizon-Labs/multilingual-reranker-small": "onnx/model.onnx",
    "Horizon-Labs/multilingual-reranker-base": "onnx/model.onnx",
}


def network(name: str, commit: str, kind: str) -> models.Network:
    import openvino
    from huggingface_hub import hf_hub_download

    def shipped(name: str, kind: str):
        return openvino.convert_model(hf_hub_download(name, SHIPPED[name], revision=commit))

    models.REVISIONS[name] = commit
    if name in SHIPPED:
        models._convert = shipped
    return models.Network(name, kind)


def right_places() -> dict[str, list[str]]:
    """For each question: the paragraph that answers it, in every language that has it."""
    found = defaultdict(list)
    for article in _download(SQUAD):
        for paragraph in article["paragraphs"]:
            for asked in paragraph["qas"]:
                found[asked["question"]].append(paragraph["context"])
    sets = [_download(XQUAD.format(language)) for language in LANGUAGES]
    for articles in zip(*sets, strict=True):
        for paragraphs in zip(*(a["paragraphs"] for a in articles), strict=True):
            same_place = [p["context"] for p in paragraphs]
            for paragraph in paragraphs:
                for asked in paragraph["qas"]:
                    found[asked["question"]] += same_place
    return found


def around(answer: str, context: str) -> list[str]:
    """The answer with the few letters around it, everywhere it stands in its paragraph. Enough to
    know the passage again after a long paragraph was cut."""
    context, answer = " ".join(context.split()), " ".join(answer.split())
    places = [i for i in range(len(context)) if context.startswith(answer, i)]
    return [context[max(0, i - 15) : i + len(answer) + 15].strip() for i in places]


def cases() -> tuple[list[str], list[tuple]]:
    """The passages of the big library, and (question, kind, positions of the right passages)."""
    libraries, questions = halves()["choose"]
    texts = [text for document in libraries[0].values() for text in split(document)]
    plain = [" ".join(text.split()) for text in texts]
    places, found = right_places(), []
    for asked in questions:
        if asked.library or not asked.answers:
            continue
        near = {
            piece
            for context in places[asked.question]
            for answer in asked.answers
            for piece in around(answer, context)
        }
        right = {i for i, text in enumerate(plain) if any(piece in text for piece in near)}
        if right:
            found.append((asked.question, asked.kind, right))
    return texts, found


def vectors(name: str, texts: list[str], question: bool) -> np.ndarray:
    commit, for_question, for_passage, how = CANDIDATES[name]
    model = network(name, commit, "AutoModel")
    before = for_question if question else for_passage
    made: list = [None] * len(texts)
    for position, encoded, (tokens,) in model.run([before + t for t in texts]):
        mask = np.array(encoded.attention_mask) == 1
        vector = tokens[mask].mean(axis=0) if how == "mean" else tokens[mask][0]
        made[position] = vector / np.linalg.norm(vector)
    if not np.isfinite(made).all():
        raise ValueError(f"{name} gave no numbers for some texts")
    return np.array(made, dtype="float32")


def ranked(name: str, texts, asked) -> list[list[int]]:
    """The first 50 passages for each question, by words and meaning together."""
    saved = SAVED / f"{name.replace('/', '--')}.json"
    if saved.exists():
        return json.loads(saved.read_text())
    start = time.perf_counter()
    library = vectors(name, texts, question=False)
    middle = time.perf_counter()
    each = vectors(name, [question for question, *_ in asked], question=True)
    print(f"{(middle - start) / len(texts) * 1000:.0f} ms a passage, {memory()}")
    words, lists = WordIndex(texts), []
    for (question, *_), vector in zip(asked, each, strict=True):
        found = [nearest(library, vector, 100)]
        if words.can_match(question):
            found.append(words.search(question, 100))
        lists.append([int(i) for i in (fuse(*found) if len(found) > 1 else found[0])[:50]])
    SAVED.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(lists))
    return lists


def memory() -> str:
    return f"{psutil.Process().memory_info().rss / 1e9:.1f} GB"


def report(asked, lists, tops: tuple[int, ...]) -> None:
    for kind in [*sorted({kind for _, kind, _ in asked}), "all"]:
        some = [(r, li) for (_, k, r), li in zip(asked, lists, strict=True) if kind in (k, "all")]
        hits = [sum(bool(right & set(found[:top])) for right, found in some) for top in tops]
        print(
            f"  {kind}: {len(some)} asked, "
            + ", ".join(f"{hit} in first {top}" for hit, top in zip(hits, tops, strict=True))
        )


def main(what: str, name: str, embedder: str = models.EMBEDDER) -> None:
    texts, asked = cases()
    print(f"{name}: {len(texts)} passages, {len(asked)} questions")
    if what == "search":
        return report(asked, ranked(name, texts, asked), (3, 20, 50))
    lists = ranked(embedder, texts, asked)
    model, sorted_lists, seconds = models.Reranker.__new__(models.Reranker), [], []
    model._network = network(name, RERANKERS[name], "AutoModelForSequenceClassification")
    for (question, *_), found in zip(asked, lists, strict=True):
        start = time.perf_counter()
        sorted_lists.append([i for i, _ in rerank(question, found[:20], texts, model)])
        seconds.append(time.perf_counter() - start)
    print(f"{np.median(seconds):.1f} s a question, {memory()}")
    return report(asked, sorted_lists, (1, 3, 20))


if __name__ == "__main__":
    main(*sys.argv[1:])
