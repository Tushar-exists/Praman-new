import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

from praman.data import download, load_passages, load_questions
from praman.index import Index
from praman.models import Embedder, Reader, Reranker
from praman.pipeline import HINDI, fuse

DEPTH = 100
READ = 5


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-group", type=int, default=400)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1, help="split the work between machines")
    parser.add_argument("--out", type=Path, default=Path("data/scores.jsonl"))
    args = parser.parse_args()

    sources = download(Path("data/raw"))
    passages = load_passages(sources)
    questions = load_questions(sources, args.per_group)[args.shard :: args.shards]
    embedder, reranker, reader = Embedder(), Reranker(), Reader()

    folder = Path("data/index")
    start = time.time()
    if folder.exists():
        index = Index.load(folder)
    else:
        index = Index.build(passages, embedder)
        index.save(folder)
    print(
        f"{len(passages)} passages, {len(questions)} questions, index in {time.time() - start:.0f}s"
    )

    with args.out.open("w", encoding="utf-8") as file:
        for number, question in enumerate(questions, 1):
            file.write(json.dumps(collect(question, index, embedder, reranker, reader)) + "\n")
            if number % 100 == 0:
                print(number, f"{time.time() - start:.0f}s", flush=True)


def collect(question, index, embedder, reranker, reader) -> dict:
    ids = [p.id for p in index.passages]
    times = {}

    def timed(step, call):
        start = time.perf_counter()
        value = call()
        times[step] = round((time.perf_counter() - start) * 1000, 1)
        return value

    words = timed("words", lambda: index.by_words(question.text, DEPTH))
    meaning = timed("meaning", lambda: index.by_meaning(embedder.question(question.text), DEPTH))
    pool = meaning if HINDI.search(question.text) else fuse(words, meaning)[:DEPTH]
    texts = [index.passages[i].text for i in pool]
    scores = timed("rerank_20", lambda: reranker.scores(question.text, texts[:20]))
    scores += timed("rerank_rest", lambda: reranker.scores(question.text, texts[20:]))

    def best(count):
        return sorted(range(min(count, len(pool))), key=lambda i: -scores[i])[:READ]

    # Read every passage any stage could hand to the reader.
    wanted = sorted({*range(READ), *best(20), *best(DEPTH)} & set(range(len(pool))))
    extra = [i for i in meaning[:READ] if i not in {pool[w] for w in wanted}]
    read_ids = [pool[w] for w in wanted] + extra
    spans = reader.read(question.text, [index.passages[i].text for i in read_ids])
    timed("read_5", lambda: reader.read(question.text, texts[:READ]))
    reads = {
        ids[i]: [index.passages[i].text[span.start : span.end], span.confidence]
        for i, span in zip(read_ids, spans, strict=True)
    }
    return {
        **asdict(question),
        "words": [ids[i] for i in words],
        "meaning": [ids[i] for i in meaning],
        "pool": [ids[i] for i in pool],
        "rerank": [round(s, 4) for s in scores],
        "reads": reads,
        "ms": times,
    }


if __name__ == "__main__":
    main()
