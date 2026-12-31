from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from ..engine import Engine
from . import Key, Visitor

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Ask(BaseModel):
    question: Question


class Proof(BaseModel):
    source: int  # counts from 1 in sources
    before: str
    after: str


class Source(BaseModel):
    document: str
    text: str
    ranks: dict[str, int]  # the place in each search that found it


class HeldBack(BaseModel):
    id: int
    document: str
    passages: int


class Reply(BaseModel):
    status: Literal["answered", "refused"]
    answer: str | None
    reason: Literal["no_proof", "nothing_found", "search_skipped"] | None
    proof: Proof | None
    sources: list[Source]
    version: int
    confidence: float | None = None  # the chance that the likeliest answer is right, 0 to 1
    timings_ms: dict[str, float]
    skipped: dict[str, str]
    held_back: list[HeldBack]  # passages that may hold orders for the AI, and were not searched
    id: str | None = None


def routes(engine: Engine) -> APIRouter:
    api = APIRouter(tags=["Ask"])

    @api.post("/ask", response_model=Reply)
    def ask(body: Ask, key: Key, visitor: Visitor):
        """The exact words that answer the question, with their source, or "refused"."""
        return engine.ask(key, body.question, visitor)

    @api.get("/requests")
    def list_requests(key: Key):
        """The latest questions, with the version, the models and the time of each step."""
        return engine.store.requests.latest(key["id"])

    @api.get("/requests/{request}", response_model=Reply)
    def show_request(request: str, key: Key):
        """The whole reply to an earlier question, as it was given."""
        return engine.replay(key["id"], request)

    return api
