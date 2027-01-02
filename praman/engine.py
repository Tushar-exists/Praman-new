"""What Praman can do with a key. The HTTP API and the MCP address both go through here."""

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import asdict

from . import evals, orders, pipeline
from .config import Config
from .documents import read, sentences, split
from .headings import paths
from .jobs import Job, Jobs
from .limiter import Limiter, Room
from .models import Models
from .pipeline import NO_OUTLINE
from .problem import Problem
from .quotes import Texts, in_draft
from .settings import Settings, Switches
from .store import Store
from .writer import ModelChoice, Writer, read_links, write_question, write_unanswerable

log = logging.getLogger("praman")
HOUR = 3600
DAY = 24 * HOUR
READING = 4  # files that are read or wait for it. More would take the threads of everything else
QUOTES = 100  # in one check
CHOOSE_WITH = 20  # questions that try out the suggested combinations
WRITE = 20  # questions with an answer that a language model is asked for
WRITE_WITHOUT = 6  # and without
OPEN_TEXTS = 5  # projects whose whole texts stay in memory for checking quotes
PASSAGES = 8  # that a search returns for another AI to read
TOGETHER = 4  # passages that a language model reads in one call for the graph


class Engine:
    def __init__(self, config: Config, store: Store, models: Models):
        self.config, self.store, self.models = config, store, models
        self.jobs, self.limiter = Jobs(), Limiter()
        self.room = Room(config.waiting, "Many people are asking right now. Try again in a minute.")
        self._texts: OrderedDict[str, tuple[int, Texts]] = OrderedDict()
        self._texts_lock = threading.Lock()
        self.desk = Room(READING, "Many files are being read right now. Try again in a minute.")

    # Keys and settings

    def create_key(self, name: str, visitor: str) -> dict:
        if self.config.public:
            most = self.config.keys_per_day
            message = f"You can create {most} keys a day. Try again tomorrow, or run it yourself."
            self.limiter.count(f"new {visitor}", most, DAY, message)
        key_id, secret = self.store.keys.create(name)
        return {"id": key_id, "name": name, "key": secret}

    def tidy(self) -> None:
        """A public server deletes the projects that nobody used for a while."""
        if self.config.public:
            deleted = self.store.keys.delete_unused(self.config.keep_days)
            log.info("Deleted %s unused projects", deleted)

    def save_settings(self, key_id: str, switches: Switches) -> dict:
        if switches.graph and not self.library(key_id).graph:
            raise Problem(422, "Build the knowledge graph first. Then this switch can work.")
        if switches.outline and not self.library(key_id).outline:
            raise Problem(422, NO_OUTLINE)
        settings = Settings(**switches.model_dump())
        if switches.limit:
            found = self._find_limit(key_id, switches, switches.limit)
            if found["problem"]:
                raise Problem(422, found["problem"])
            settings = settings.model_copy(update={"answer_above": found["answer_above"]})
            choose, _ = evals.split(self.store.tests.questions(key_id))
            self.store.tests.mark_used(key_id, [q["id"] for q in choose])
        return {"version": self.store.keys.save_settings(key_id, settings)}

    def limits(self, key_id: str) -> list[dict]:
        """What each limit would do to the active version, from its latest test run."""
        _, settings = self.store.keys.active(key_id)
        found = []
        for limit in (5, 10, 20):
            try:
                found.append(self._find_limit(key_id, settings, limit))
            except Problem as problem:
                found.append({"limit": limit, "problem": problem.message})
        return found

    def _find_limit(self, key_id: str, switches: Switches, limit: int) -> dict:
        _, active = self.store.keys.active(key_id)
        wanted = switches.model_copy(update={"limit": None})
        changed = Settings(**wanted.model_dump()).without_limit() != active.without_limit()
        if changed or active.format != Settings().format:  # a limit is always of the newest format
            raise Problem(422, "Save these switches and run a test first. The limit builds on it.")
        run = self.fresh_run(key_id)
        if not run:
            raise Problem(422, "Run a test on the active version first. The limit builds on it.")
        rows = {row["question_id"]: row for row in self.store.tests.outcomes(key_id, run["id"])}
        halves = evals.split(
            [q for q in self.store.tests.questions(key_id) if q["id"] in rows],
        )
        choose, check = ([rows[q["id"]] for q in half] for half in halves)
        return evals.find_limit(limit, choose, check)

    # Documents and questions

    def count_upload(self, visitor: str) -> None:
        if self.config.public:
            most = self.config.uploads_per_hour
            self.limiter.count(f"file {visitor}", most, HOUR, f"The limit is {most} files an hour.")

    def add_document(self, key_id: str, name: str, raw: bytes) -> dict:
        started = time.perf_counter()
        with self.desk.enter():
            whole, headings = read(raw, name)
            texts = split(whole)
        most = self.config.passages
        if len(texts) > most:  # said before the slow part, not after it
            raise Problem(413, f"This file has {len(texts)} passages. A key holds up to {most}.")
        with self.room.enter():
            texts, held_back = orders.separate(texts, self.models.is_order)
            above = paths(whole, texts, headings)
            added = self.store.documents.add(
                key_id, name, whole, texts, held_back, above, self.models.embedder
            )
        return added | {"seconds": round(time.perf_counter() - started, 1)}

    def library(self, key_id: str):
        return self.store.documents.library(key_id, self.models.embedder.name)

    def _count_question(self, key: dict, visitor: str) -> None:
        who = visitor if key["read_only"] else key["id"]
        most = self.config.questions_per_minute
        self.limiter.count(f"ask {who}", most, 60, f"The limit is {most} questions a minute.")

    def check(self, key: dict, quotes: list[str], visitor: str) -> list[dict]:
        """Do these quotes stand in the documents? Nothing of them is saved."""
        self._count_question(key, visitor)
        with self.room.enter():
            texts = self._whole_texts(key["id"])
            return [asdict(texts.check(quote)) for quote in quotes]

    def check_draft(self, key: dict, draft: str, visitor: str) -> dict:
        pieces = in_draft(draft)
        quotes = [text for text, is_quote in pieces if is_quote]
        if len(quotes) > QUOTES:
            raise Problem(413, f"This draft has {len(quotes)} quotes. Up to {QUOTES} at once.")
        checked = iter(self.check(key, quotes, visitor))
        return {
            "pieces": [
                {"text": text, "checked": next(checked) if is_quote else None}
                for text, is_quote in pieces
            ],
            "quotes": len(quotes),
            # A clean page must not look as if everything in it was checked.
            "sentences_without_quote": sum(
                not any(quote in sentence or sentence in quote for quote in quotes)
                for sentence in sentences(draft)
            ),
        }

    def _whole_texts(self, key_id: str) -> Texts:
        state = self.store.documents.state(key_id)
        if not state:
            raise Problem(409, "Add a document first.")
        with self._texts_lock:
            kept = self._texts.get(key_id)
            if not kept or kept[0] != state:
                kept = self._texts[key_id] = (state, Texts(self.store.documents.whole(key_id)))
            self._texts.move_to_end(key_id)
            if len(self._texts) > OPEN_TEXTS:
                self._texts.popitem(last=False)
            return kept[1]

    def search(self, key: dict, question: str, visitor: str) -> dict:
        """The best passages, for another AI to read. No answer, and so no refusal."""
        self._count_question(key, visitor)
        library = self._library_with_text(key["id"])
        version, settings = self.store.keys.active(key["id"])
        with self.room.enter():
            found = pipeline.find(question, library, settings, self.models, PASSAGES)
        log.info("key=%s v%s search %s", key["id"], version, found.timings_ms)
        return {
            "passages": [{"document": s.document, "text": s.text} for s in found.sources],
            "held_back": self.store.documents.held_back(key["id"]),
            "version": version,
        }

    def ask(self, key: dict, question: str, visitor: str) -> dict:
        self._count_question(key, visitor)
        library = self._library_with_text(key["id"])
        version, settings = self.store.keys.active(key["id"])
        with self.room.enter():
            result = pipeline.ask(question, library, settings, self.models)
        reply = self._reply(result, version)
        reply["held_back"] = self.store.documents.held_back(key["id"])
        if not key["read_only"]:
            reply["id"] = self.store.requests.add(key["id"], question, reply, self.models.names)
        # Never the question, the answer or the key.
        log.info("key=%s v%s %s %s", key["id"], version, reply["status"], reply["timings_ms"])
        return reply

    def replay(self, key_id: str, request: str) -> dict:
        reply = self.store.requests.reply(key_id, request)
        if not reply:
            raise Problem(404, "There is no such request.")
        return reply

    @staticmethod
    def _reply(result: pipeline.Result, version: int) -> dict:
        return {
            "status": "answered" if result.answer else "refused",
            "answer": result.answer,
            "reason": result.reason,
            "proof": result.proof,
            "sources": [vars(source) for source in result.sources],
            "version": version,
            "confidence": result.confidence,
            "timings_ms": result.timings_ms,
            "skipped": result.skipped,
        }

    def _library_with_text(self, key_id: str):
        library = self.library(key_id)
        if not library.texts:
            raise Problem(409, "Add a document first.")
        return library

    # Tests

    def fresh_run(self, key_id: str) -> dict | None:
        """The latest run of the active version, unless the documents changed since."""
        version, _ = self.store.keys.active(key_id)
        state = self.store.documents.state(key_id)
        for run in self.store.tests.runs(key_id):
            if run["version"] == version and run["documents_state"] == state:
                return run
        return None

    def start_test(self, key_id: str) -> dict:
        questions = self._questions(key_id, at_least=1)
        library = self._library_with_text(key_id)
        self._count_test(key_id)
        version, settings = self.store.keys.active(key_id)
        state = self.store.documents.state(key_id)

        def work(job: Job) -> None:
            attempts = []
            for question in questions:
                attempts.append(evals.try_question(question, library, settings, self.models))
                job.step()
            self.store.tests.save_run(key_id, version, state, attempts)

        return self.jobs.start(key_id, "test", len(questions), work)

    def start_suggestion(self, key_id: str) -> dict:
        questions = self._questions(key_id, at_least=10)
        library = self._library_with_text(key_id)
        self._count_test(key_id)
        state = self.store.documents.state(key_id)
        choose, _ = evals.split(questions)
        with_answer = [q for q in choose if q["answer"] is not None]
        without = [q for q in choose if q["answer"] is None][: CHOOSE_WITH // 4]
        choose = with_answer[: CHOOSE_WITH - len(without)] + without
        combinations = len(evals.combinations(library))

        def work(job: Job) -> None:
            self.store.tests.mark_used(key_id, [q["id"] for q in choose])
            results = evals.compare(choose, library, self.models, job.step)
            self.store.tests.save_suggestion(key_id, state, results)

        return self.jobs.start(key_id, "suggestion", len(choose) * combinations, work)

    def _questions(self, key_id: str, at_least: int) -> list[dict]:
        questions = self.store.tests.questions(key_id)
        if len(questions) < at_least:
            word = "question" if at_least == 1 else "questions"
            raise Problem(409, f"Add at least {at_least} test {word} first.")
        return questions

    def _count_test(self, key_id: str) -> None:
        if self.config.public:
            most = self.config.tests_per_day
            self.limiter.count(f"test {key_id}", most, DAY, f"The limit is {most} tests a day.")

    def add_questions(self, key_id: str, questions: list[tuple], written_by: str) -> None:
        most = self.config.test_questions
        if len(self.store.tests.questions(key_id)) + len(questions) > most:
            raise Problem(409, f"A key holds up to {most} test questions.")
        self.store.tests.add(key_id, questions, written_by)

    # Work for the user's own language model

    def writer(self, choice: ModelChoice) -> Writer:
        return Writer(choice, self.config.model_url)

    def start_writing(self, key_id: str, choice: ModelChoice) -> dict:
        model = self.writer(choice)
        library = self._library_with_text(key_id)
        settings = Settings(limit=None)
        # Spread evenly over all documents, so that one long file doesn't fill the test.
        count = min(len(library.texts), WRITE + WRITE_WITHOUT)
        picked = [i * len(library.texts) // count for i in range(count)]
        without = (
            set(picked[:: max(1, count // WRITE_WITHOUT)][:WRITE_WITHOUT]) if count > 1 else ()
        )

        def search(question: str) -> list[str]:
            found = pipeline.ask(question, library, settings, self.models)
            return [source.text for source in found.sources]

        def work(job: Job) -> None:
            made = []
            for i in picked:
                passage = (library.documents[i], library.texts[i])
                made.append(
                    write_unanswerable(model, *passage, search)
                    if i in without
                    else write_question(model, *passage)
                )
                job.step()
            known = {q["question"] for q in self.store.tests.questions(key_id)}
            kept = [q for q in dict.fromkeys(made) if q and q[0] not in known]
            if not kept:
                raise Problem(422, "This model wrote no question that passed the checks.")
            self.add_questions(key_id, kept, "model")

        return self.jobs.start(key_id, "questions", count, work)

    def graph(self, key_id: str, search: str) -> dict:
        unread = len(self.store.links.unread(key_id))
        return {
            **self.store.links.size(key_id),
            "unread": unread,
            "calls": -(-unread // TOGETHER),
            "shown": self.store.links.around(key_id, search, most=150),
        }

    def start_graph(self, key_id: str, choice: ModelChoice) -> dict:
        model = self.writer(choice)
        unread = self.store.links.unread(key_id)
        if not unread:
            raise Problem(409, "The graph already covers every passage.")
        batches = [unread[i : i + TOGETHER] for i in range(0, len(unread), TOGETHER)]

        def work(job: Job) -> None:
            try:
                for batch in batches:  # saved one by one, so a stopped build keeps its work
                    links = read_links(model, batch)
                    self.store.links.save(key_id, [p["id"] for p in batch], links)
                    job.step()
            finally:
                self.store.documents.forget(key_id)

        return self.jobs.start(key_id, "graph", len(batches), work)
