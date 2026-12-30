import logging
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .engine import Engine
from .library import Unreadable, read_document, split
from .pipeline import Result
from .score import settings_from, turned
from .store import Store
from .writer import TestQuestion

log = logging.getLogger("praman")
MAX_BYTES = 5_000_000
MAX_PASSAGES = 600
MAX_PROJECTS = 200
MAX_OWN_TESTS = 100
PER_MINUTE = 60


class NewProject(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    style: Literal["quote", "written"] = "quote"


class NewTest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    answer: str | None = Field(default=None, max_length=300)


class Dial(BaseModel):
    allowed: Literal[0.05, 0.1, 0.2] | None  # the highest share of wrong answers, or balanced


class Verdict(BaseModel):
    right: bool


def describe(result: Result, style: str) -> dict:
    """In the written style the model may also decline, and then the quote is not offered either."""
    written = style == "written"
    answer = result.written if written else result.answer
    ordered = result.evidence_in_order()
    return {
        "status": "answered" if answer else "refused",
        "answer": answer,
        "style": style,
        "confidence": round(result.confidence, 2),
        "quote": result.quote if answer else None,
        "quoted_from": ordered.index(result.evidence[0]) + 1 if result.quote and answer else None,
        "searched_wider": result.corrected,
        "sources": [
            {
                "number": number,
                "document": e.passage.title,
                "text": e.passage.text,
                "position": e.position,
                "ranks": e.ranks,
            }
            for number, e in enumerate(ordered, 1)
        ],
        "timings_ms": result.timings_ms,
    }


def add_routes(app: FastAPI, engine: Engine, store: Store) -> FastAPI:
    # Every call needs a key in a header, never a cookie, so any website may use the API.
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )
    recent: dict[str, deque] = defaultdict(deque)

    def limit(who: str) -> None:
        calls, now = recent[who], time.monotonic()
        while calls and calls[0] < now - 60:
            calls.popleft()
        if len(calls) >= PER_MINUTE:
            raise HTTPException(429, f"The limit is {PER_MINUTE} calls a minute. Wait a little.")
        calls.append(now)

    def signed_in(authorization: Annotated[str, Header()] = "") -> dict:
        found = store.project(authorization.removeprefix("Bearer ").strip())
        if not found:
            raise HTTPException(401, "This key is not known. Projects here are temporary.")
        limit(found["id"])
        return found

    def owner(project: Annotated[dict, Depends(signed_in)]) -> dict:
        if project["read_only"]:
            raise HTTPException(403, "The sample can't be changed. Create your own project.")
        return project

    Reader = Annotated[dict, Depends(signed_in)]
    Owner = Annotated[dict, Depends(owner)]

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/projects", status_code=201)
    def create(body: NewProject, request: Request):
        limit(f"new {request.client.host if request.client else ''}")
        project, key = store.create(body.name.strip())
        store.make_room(MAX_PROJECTS)
        return {"id": project, "name": body.name.strip(), "key": key}

    @app.get("/v1/project")
    def project(project: Reader):
        return {
            "id": project["id"],
            "name": project["name"],
            "read_only": bool(project["read_only"]),
            "can_write": engine.writer is not None,
            "documents": store.documents(project["id"]),
            "tests": store.tests(project["id"]),
            "report": store.report(project["id"]),
        }

    @app.delete("/v1/project", status_code=204)
    def delete(project: Owner):
        store.delete(project["id"])

    @app.post("/v1/documents", status_code=201)
    async def upload(request: Request, project: Owner, name: str = "Untitled"):
        raw = b""
        async for part in request.stream():
            raw += part
            if len(raw) > MAX_BYTES:
                raise HTTPException(413, "Files can be up to 5 MB.")
        name = re.sub(r"\s+", " ", name).strip()[:120] or "Untitled"
        return await run_in_threadpool(add, project["id"], name, raw)

    def add(project: str, name: str, raw: bytes) -> dict:
        try:
            passages = split(read_document(raw), name)
        except Unreadable as problem:
            raise HTTPException(422, str(problem)) from problem
        if len(store.index(project).passages) + len(passages) > MAX_PASSAGES:
            raise HTTPException(413, f"A project holds up to {MAX_PASSAGES} passages.")
        document = store.add_document(project, name, passages, engine.embedder)
        return {"id": document, "name": name, "passages": len(passages)}

    @app.delete("/v1/documents/{document}", status_code=204)
    def delete_document(document: str, project: Owner):
        if not store.delete_document(project["id"], document):
            raise HTTPException(404, "There is no such document.")

    @app.get("/v1/map")
    def map_of(project: Reader):
        index = store.index(project["id"])
        titles = list(dict.fromkeys(p.title for p in index.passages))
        return {
            "places": index.places(),
            "titles": titles,
            "title_of": [titles.index(p.title) for p in index.passages],
        }

    @app.post("/v1/ask")
    def ask(body: Ask, project: Reader):
        index = store.index(project["id"])
        if not index.passages:
            raise HTTPException(409, "Add a document first.")
        if body.style == "written" and not engine.writer:
            raise HTTPException(501, "Written answers need a GPU. Use the quote style.")
        started = time.perf_counter()
        settings = settings_from(store.report(project["id"]))
        reply = describe(
            engine.ask(body.question, index, settings, body.style == "written"), body.style
        )
        ms, request_id = (time.perf_counter() - started) * 1000, uuid4().hex
        if not project["read_only"]:
            store.log(
                project["id"], request_id, body.question, reply["answer"], reply["status"], ms
            )
        # The owner can read the questions in their project. The server's own log never has them.
        log.info("id=%s index=%s status=%s ms=%.0f", request_id, index.version, reply["status"], ms)
        return {"id": request_id, "ms": round(ms), "method": settings.method, **reply}

    @app.get("/v1/requests")
    def requests(project: Reader):
        return store.requests(project["id"])

    @app.post("/v1/requests/{request_id}/verdict", status_code=204)
    def judge(request_id: str, body: Verdict, project: Owner):
        if not store.judge(project["id"], request_id, body.right):
            raise HTTPException(404, "There is no such request.")

    @app.post("/v1/tests", status_code=201)
    def add_test(body: NewTest, project: Owner):
        if sum(t["own"] for t in store.tests(project["id"])) >= MAX_OWN_TESTS:
            raise HTTPException(409, f"A project holds up to {MAX_OWN_TESTS} of your own tests.")
        answer = (body.answer or "").strip() or None
        store.add_tests(project["id"], [TestQuestion(body.question.strip(), answer)], own=True)
        return store.tests(project["id"])

    @app.delete("/v1/tests/{test}", status_code=204)
    def delete_test(test: int, project: Owner):
        if not store.delete_test(project["id"], test):
            raise HTTPException(404, "There is no such test.")

    @app.post("/v1/tests/write")
    def write_tests(project: Owner):
        index = store.index(project["id"])
        if not index.passages:
            raise HTTPException(409, "Add a document first.")
        if not engine.writer:
            raise HTTPException(501, "Writing tests needs a GPU. You can add your own below.")
        made = engine.questions(index)
        if not made:
            raise HTTPException(409, "These documents are too short to write questions from.")
        store.add_tests(project["id"], made, own=False)
        return store.tests(project["id"])

    @app.post("/v1/report")
    def score(project: Owner):
        tests = [
            TestQuestion(t["question"], t["answer"], t["passage"])
            for t in store.tests(project["id"])
        ]
        if sum(t.answer is not None for t in tests) < 6:
            raise HTTPException(409, "Add at least 6 test questions with answers first.")
        store.save_report(project["id"], engine.score(store.index(project["id"]), tests))
        return store.report(project["id"])

    @app.patch("/v1/report")
    def turn(body: Dial, project: Owner):
        report = store.report(project["id"])
        if not report:
            raise HTTPException(409, "Run the test first.")
        report.pop("made")
        store.save_report(project["id"], turned(report, body.allowed))
        return store.report(project["id"])

    return app


def app_from_env() -> FastAPI:
    from .models import Embedder, Reader, Reranker
    from .pipeline import Praman
    from .sample import add_sample

    logging.basicConfig(level=logging.INFO)
    device = os.environ.get("PRAMAN_DEVICE", "cpu")
    praman = Praman(None, Embedder(device=device), Reranker(device=device), Reader(device=device))
    writer = None
    if device != "cpu":
        from .writer import Writer

        writer = Writer(device=device)
    store = Store(Path(os.environ.get("PRAMAN_DATA", "data")) / "projects")
    add_sample(store, praman)
    app = add_routes(FastAPI(title="Praman"), Engine(praman, writer), store)
    site = Path(os.environ.get("PRAMAN_SITE", "site"))
    if site.exists():
        app.mount("/", StaticFiles(directory=site, html=True))
    return app
