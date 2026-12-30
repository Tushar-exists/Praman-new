import hashlib
import json
import random
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError

SOURCES = {
    "squad_train": "https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/master/dataset/train-v2.0.json",
    "squad_dev": "https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/master/dataset/dev-v2.0.json",
    "xquad_en": "https://raw.githubusercontent.com/google-deepmind/xquad/master/xquad.en.json",
    "xquad_hi": "https://raw.githubusercontent.com/google-deepmind/xquad/master/xquad.hi.json",
}


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    text: str


@dataclass(frozen=True)
class Question:
    id: str
    group: str  # "en", "hi" or "none" (written to have no answer)
    split: str  # "tune" or "test"
    text: str
    passage_id: str
    answers: tuple[str, ...]


def passage_id(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def split_of(title: str) -> str:
    """Whole articles go to one side, so no passage is used for both tuning and testing."""
    return "tune" if int(hashlib.sha256(title.encode()).hexdigest(), 16) % 3 == 0 else "test"


def download(folder: Path) -> dict[str, list]:
    folder.mkdir(parents=True, exist_ok=True)
    loaded = {}
    for name, url in SOURCES.items():
        path = folder / f"{name}.json"
        if not path.exists():
            path.write_bytes(_fetch(url))
        loaded[name] = json.loads(path.read_text(encoding="utf-8"))["data"]
    return loaded


def _fetch(url: str, tries: int = 5) -> bytes:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except (URLError, TimeoutError):
            if attempt == tries - 1:
                raise
            time.sleep(2**attempt)


def load_passages(sources: dict[str, list]) -> list[Passage]:
    passages = {}
    for name in ("squad_train", "squad_dev", "xquad_en"):
        for article in sources[name]:
            for paragraph in article["paragraphs"]:
                text = paragraph["context"].strip()
                title = article["title"].replace("_", " ")
                passages.setdefault(passage_id(text), Passage(passage_id(text), title, text))
    return list(passages.values())


def load_questions(sources: dict[str, list], per_group: int, seed: int = 7) -> list[Question]:
    questions = []
    english_answers, gold = {}, {}
    for article in sources["xquad_en"]:
        for paragraph in article["paragraphs"]:
            for q in paragraph["qas"]:
                gold[q["id"]] = passage_id(paragraph["context"].strip())
                english_answers[q["id"]] = tuple({a["text"] for a in q["answers"]})
    for group in ("en", "hi"):
        for article in sources[f"xquad_{group}"]:
            for paragraph in article["paragraphs"]:
                for q in paragraph["qas"]:
                    questions.append(
                        Question(
                            q["id"],
                            group,
                            split_of(article["title"]),
                            q["question"],
                            gold[q["id"]],
                            english_answers[q["id"]],
                        )
                    )
    for article in sources["squad_dev"]:
        for paragraph in article["paragraphs"]:
            for q in paragraph["qas"]:
                if q["is_impossible"]:
                    questions.append(
                        Question(
                            q["id"],
                            "none",
                            split_of(article["title"]),
                            q["question"].strip(),
                            passage_id(paragraph["context"].strip()),
                            (),
                        )
                    )
    chosen = []
    for split in ("tune", "test"):
        for group in ("en", "hi", "none"):
            # Sorting by id first gives English and Hindi the same questions.
            pool = sorted(
                (q for q in questions if (q.split, q.group) == (split, group)), key=lambda q: q.id
            )
            random.Random(seed).shuffle(pool)
            chosen += pool[:per_group]
    return chosen
