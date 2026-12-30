"""Runs the models. A server with a borrowed GPU replaces this with its own version."""

import random

from . import score
from .index import Index
from .pipeline import Praman, Result, Settings
from .writer import TestQuestion, Writer

MAX_WRITTEN = 40


class Engine:
    def __init__(
        self, praman: Praman, writer: Writer | None = None, max_written: int = MAX_WRITTEN
    ):
        self.praman, self.writer, self.max_written = praman, writer, max_written

    @property
    def embedder(self):
        return self.praman.embedder

    def ask(self, question: str, index: Index, settings: Settings, written: bool) -> Result:
        result = self.praman.ask(question, index, settings)
        if written and self.writer and result.evidence:
            passages = [e.passage for e in result.evidence_in_order()]
            with result.timed("write"):
                result.written = self.writer.answer(question, passages)
        return result

    def questions(self, index: Index) -> list[TestQuestion]:
        """Spread over the documents, so one long file doesn't fill the whole test."""
        if not self.writer:
            return []
        by_title: dict[str, list] = {}
        for passage in index.passages:
            if len(passage.text.split()) >= 25:
                by_title.setdefault(passage.title, []).append(passage)
        for passages in by_title.values():
            random.Random(7).shuffle(passages)
        picked = []
        while by_title and len(picked) < self.max_written:
            for title in list(by_title):
                picked.append(by_title[title].pop())
                if not by_title[title]:
                    del by_title[title]
        return self.writer.questions(picked[: self.max_written]) if picked else []

    def score(self, index: Index, tests: list[TestQuestion]) -> dict:
        return score.run(self.praman, index, tests)
