"""One question, from the settings to an answer with its proof."""

import math
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from .confidence import NOBODY, chance, leads
from .library import Library
from .models import Models, Span
from .search.fuse import K_TRUSTED, fuse, trusted
from .search.meaning import nearest
from .search.rerank import rerank
from .search.second_look import is_weak, look_again
from .settings import Settings

WIDE = 100  # passages that each search returns
OLD_MODEL = "A file was read by an older model. Upload it again."
NO_OUTLINE = (
    "No document has headings to search by. If yours do and were added before outline search was, "
    "upload them again."
)
READ_UNRANKED = 5  # without reranking, the right passage often stands lower


@dataclass
class Source:
    document: str
    text: str
    ranks: dict[str, int]  # its place in each list that held it, from 1


@dataclass
class Result:
    answer: str | None = None
    reason: str | None = None  # why there is no answer: see ask()
    proof: dict | None = None  # which source, and its text before and after the answer
    best: str | None = None  # the likeliest answer, even when it is not good enough to give
    best_source: int = 0  # the position in `sources` that it was read from
    confidence: float | None = None  # the chance that `best` is right, from 0 to 1
    signs: list[tuple] = field(default_factory=list)  # what `confidence` is made of: see _read()
    sources: list[Source] = field(default_factory=list)
    lists: dict[str, list[int]] = field(default_factory=dict)  # passages after each step, in order
    scores: dict[int, float] = field(default_factory=dict)  # from the reranker, for each passage
    timings_ms: dict[str, float] = field(default_factory=dict)  # one entry for each step that ran
    skipped: dict[str, str] = field(default_factory=dict)  # switched on, but not run, and why

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        start = time.perf_counter()
        yield
        self.timings_ms[name] = round((time.perf_counter() - start) * 1000, 1)


def ask(question: str, library: Library, settings: Settings, models: Models) -> Result:
    """A refusal has one of three reasons. "search_skipped": no search could run.
    "nothing_found": the searches found no passage. "no_proof": no passage held a good answer."""
    most = settings.read if settings.rerank else READ_UNRANKED
    result = find(question, library, settings, models, most)
    if not result.reason:
        fits = [result.scores.get(position) for position in result.lists["final"]]
        _read(question, fits, settings, models, result)
    return result


def find(question: str, library: Library, settings: Settings, models: Models, most: int) -> Result:
    """The best passages for a question, without reading an answer out of them."""
    result = Result()
    searches = _search(question, library, settings, models, result)
    result.lists |= searches
    if not searches:
        result.reason = "search_skipped"
        return result

    ranking = next(iter(searches.values()))
    if len(searches) > 1:
        with result.step("fuse"):
            ranking = result.lists["fuse"] = _join(question, searches, library, settings)
    if not ranking:
        result.reason = "nothing_found"
        return result

    if settings.rerank:
        result.scores = _reorder(question, ranking, library, settings, models, result)
        ranking = list(result.scores)
    best = ranking[:most]
    result.lists["final"] = best
    lists = searches | {"final": best}
    result.sources = [
        Source(
            library.documents[position],
            library.texts[position],
            {name: ranks.index(position) + 1 for name, ranks in lists.items() if position in ranks},
        )
        for position in best
    ]
    return result


def _search(question, library, settings, models, result) -> dict[str, list[int]]:
    found, vector = {}, None
    if settings.words:
        if library.words.can_match(question):
            with result.step("words"):
                found["words"] = library.words.search(question, WIDE)
        else:
            result.skipped["words"] = "The documents hold none of the question's words."
    if settings.meaning:
        if library.vectors is not None:
            with result.step("meaning"):
                vector = models.embedder.question(question)
                found["meaning"] = nearest(library.vectors, vector, WIDE)
        else:
            result.skipped["meaning"] = OLD_MODEL
    if settings.graph:
        things = library.graph.named(question)
        if things:
            with result.step("graph"):
                found["graph"] = library.graph.search(things, settings.graph_steps, WIDE)
        else:
            result.skipped["graph"] = "The question names nothing that is in the graph."
    if settings.outline:
        if library.vectors is None:
            result.skipped["outline"] = OLD_MODEL
        elif not library.outline:
            result.skipped["outline"] = NO_OUTLINE
        else:
            with result.step("outline"):
                if vector is None:
                    vector = models.embedder.question(question)
                found["outline"] = library.outline.search(library.vectors, vector, WIDE)
    return found


def _join(question, searches, library, settings) -> list[int]:
    if settings.format == 1:
        return fuse(*searches.values())
    lists: dict[str, list[int] | dict[int, float]] = dict(searches)
    if "words" in searches:
        holders = library.words.holders(question)
        lists["words"] = trusted(searches["words"], holders, len(library.texts))
    return fuse(*lists.values(), k=K_TRUSTED)


def _reorder(question, ranking, library, settings, models, result) -> dict[int, float]:
    """The score of every compared passage, best first."""
    with result.step("rerank"):
        first = ranking[: settings.compare]
        scored = rerank(question, first, library.texts, models.reranker)
    result.lists["rerank"] = [position for position, _ in scored]
    if settings.second_look:
        if not is_weak(scored, settings.weak_below):
            result.skipped["second_look"] = "The first try was good enough."
        elif len(ranking) <= settings.compare:
            result.skipped["second_look"] = "There were no more passages to compare."
        else:
            with result.step("second_look"):
                further = settings.look_further
                scored = look_again(
                    question, ranking, scored, further, library.texts, models.reranker
                )
            result.lists["second_look"] = [position for position, _ in scored]
    return dict(scored)


def _read(question, rerank_scores, settings, models, result) -> None:
    """Reads each passage for itself, then takes the answer that is most likely right."""
    texts = [source.text for source in result.sources]
    with result.step("read"):
        spans = models.reader.read(question, texts)
    spans = [
        span if _is_sound(span, text) else Span(0, 0, NOBODY)
        for text, span in zip(texts, spans, strict=True)
    ]
    places = [_tidy(text, span.start, span.end) for text, span in zip(texts, spans, strict=True)]
    answers = [text[start:end] for text, (start, end) in zip(texts, places, strict=True)]
    scores = [span.score for span in spans]
    signs = [answers, scores, leads(answers, scores), rerank_scores]
    # The place in the meaning search is a sign of its own, where both that and the reranker ran.
    if settings.format == 2 and settings.rerank and "meaning" in result.lists:
        signs[2] = leads(answers, scores, [span.rival for span in spans])
        signs.append([math.log(s.ranks.get("meaning", WIDE + 1)) for s in result.sources])
    result.signs = list(zip(*signs, strict=True))
    chances = [chance(*numbers) if answer else 0.0 for answer, *numbers in result.signs]
    best = max(range(len(chances)), key=chances.__getitem__)
    result.confidence = round(chances[best], 3)
    if answers[best]:
        result.best, result.best_source = answers[best], best
    if not answers[best] or result.confidence < settings.answer_above:
        result.reason = "no_proof"
        return
    result.answer = answers[best]
    # Not positions: Python and JavaScript count an emoji differently, which would move the mark.
    start, end = places[best]
    result.proof = {
        "source": best + 1,
        "before": texts[best][:start],
        "after": texts[best][end:],
    }


def _is_sound(span: Span, text: str) -> bool:
    """An answer must be a piece of its passage, with a real number for a score."""
    return 0 <= span.start <= span.end <= len(text) and math.isfinite(span.score)


def _tidy(text: str, start: int, end: int) -> tuple[int, int]:
    """The tokenizer counts the space before a word as part of it, and a full stop after it."""
    marked = text[start:end]
    start += len(marked) - len(marked.lstrip())
    return start, start + len(marked.strip().rstrip(".,;:。、"))
