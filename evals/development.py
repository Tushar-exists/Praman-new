"""Questions to develop with, so that the sample stays an honest final exam.

Two halves that share no document: one to choose with, one to check with. They come from two public
sets, SQuAD 2.0 and XQuAD, and from six short documents written for this, such as house rules.
A question can be in another language than its document, and a third has no answer in it."""

import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import httpx

SQUAD = "https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json"
XQUAD = "https://raw.githubusercontent.com/google-deepmind/xquad/master/xquad.{}.json"
LANGUAGES = ["ar", "de", "el", "en", "es", "hi", "ro", "ru", "th", "tr", "vi", "zh"]
SMALL = Path(__file__).with_name("small_documents.json")
KINDS = {  # and how many questions of each go into one half
    "english": 30,
    "english, no answer": 30,  # written to look answerable
    "other language, English document": 50,
    "translated document": 50,
    "passage removed": 30,
}


@dataclass(frozen=True)
class Question:
    library: int  # which set of documents it is asked about
    kind: str
    question: str
    answers: tuple[str, ...]  # any of them is right. None: the documents don't have it


def halves() -> dict[str, tuple[list[dict[str, str]], list[Question]]]:
    """For each half: its libraries, as {document name: text}, and its questions."""
    squad = {article["title"]: article["paragraphs"] for article in _download(SQUAD)}
    xquad = {language: _download(XQUAD.format(language)) for language in LANGUAGES}
    title_of = {p["context"]: title for title, paragraphs in squad.items() for p in paragraphs}
    whole, short = [], []  # articles that SQuAD holds in full, and those with five paragraphs
    for number, article in enumerate(xquad["en"]):
        found = [title_of[p["context"]] for p in article["paragraphs"] if p["context"] in title_of]
        (whole if found else short).append((number, found[0] if found else None))
    luck = random.Random(5)
    luck.shuffle(whole)
    luck.shuffle(short)
    in_full, translated = whole[:20], whole[20:] + short

    made = {}
    for half, first in (("choose", 1), ("check", 0)):
        documents, pool = {}, {kind: [] for kind in KINDS}
        for number, title in in_full[first::2]:
            documents[title.replace("_", " ") + ".md"] = _join(squad[title])
            _ask_english(squad[title], pool)
            _ask_in_other_languages(xquad, number, title_of, luck, pool)
        for number, _ in translated[first::2]:
            documents[f"notes {number}.md"] = _translate(xquad, number, luck, pool)
        questions = [
            Question(0, kind, *asked)
            for kind, count in KINDS.items()
            for asked in luck.sample(pool[kind], count)
        ]
        luck.shuffle(questions)
        libraries = [documents]
        for small in json.loads(SMALL.read_text("utf-8"))[half]:
            for text, answer in small["questions"]:
                kind = "short document" if answer else "short document, no answer"
                answers = (answer,) if answer else ()
                questions.append(Question(len(libraries), kind, text, answers))
            libraries.append({small["name"]: small["text"]})
        made[half] = libraries, questions
    return made


def not_learned_from() -> list[dict]:
    """The articles of SQuAD that are not in the half to choose with, in any language."""
    documents = halves()["choose"][0][0]
    english = _download(XQUAD.format("en"))
    translated = [int(name[6:-3]) for name in documents if name.startswith("notes ")]
    seen = "\n".join([*documents.values(), *(_join(english[n]["paragraphs"]) for n in translated)])
    return [
        article
        for article in _download(SQUAD)
        if not any(p["context"] in seen for p in article["paragraphs"])
    ]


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


def right_passages(asked: Question, texts: list[str], places: dict[str, list[str]]) -> set[int]:
    """The positions of the passages that hold the answer, at the place where it is the answer.
    In a short document, every place with these words counts."""
    plain = [" ".join(text.split()) for text in texts]
    if asked.library:
        near = {" ".join(answer.split()) for answer in asked.answers}
    else:
        contexts = places.get(asked.question, [])
        near = {p for c in contexts for answer in asked.answers for p in around(answer, c)}
    return {i for i, text in enumerate(plain) if any(piece in text for piece in near)}


def _download(address: str) -> list[dict]:
    return httpx.get(address, timeout=60, follow_redirects=True).raise_for_status().json()["data"]


def _join(paragraphs: list[dict]) -> str:
    return "\n\n".join(paragraph["context"] for paragraph in paragraphs)


def _ask_english(paragraphs, pool) -> None:
    for paragraph in paragraphs:
        for asked in paragraph["qas"]:
            answers = tuple(answer["text"] for answer in asked["answers"])
            pool["english" if answers else "english, no answer"].append(
                (asked["question"], answers)
            )


def _ask_in_other_languages(xquad, number, title_of, luck, pool) -> None:
    others = [language for language in LANGUAGES if language != "en"]
    for place, paragraph in enumerate(xquad["en"][number]["paragraphs"]):
        if paragraph["context"] not in title_of:
            continue
        for at, asked in enumerate(paragraph["qas"]):
            same_place = xquad[luck.choice(others)][number]["paragraphs"][place]
            pool["other language, English document"].append(
                (same_place["qas"][at]["question"], (asked["answers"][0]["text"],))
            )


def _translate(xquad, number, luck, pool) -> str:
    """The article in some language, without one of its paragraphs. Questions about that one have
    no answer any more."""
    language, removed = luck.choice(LANGUAGES), luck.randrange(5)
    paragraphs = xquad[language][number]["paragraphs"]
    text = _join([p for place, p in enumerate(paragraphs) if place != removed])
    for place, paragraph in enumerate(paragraphs):
        for at, asked in enumerate(paragraph["qas"]):
            asks_in = luck.choice([language, luck.choice(LANGUAGES), luck.choice(LANGUAGES)])
            question = xquad[asks_in][number]["paragraphs"][place]["qas"][at]["question"]
            answer = asked["answers"][0]["text"]
            if place != removed:
                pool["translated document"].append((question, (answer,)))
            elif answer not in text:
                pool["passage removed"].append((question, ()))
    return text
