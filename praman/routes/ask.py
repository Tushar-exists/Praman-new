from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints, model_validator

from ..engine import QUOTES, Engine
from ..quotes import Checked
from . import Key, Visitor

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Ask(BaseModel):
    question: Question


class Check(BaseModel):
    """Quotes, or a whole draft in which the text between quotation marks is checked."""

    quotes: list[Annotated[str, StringConstraints(min_length=1, max_length=5000)]] = Field(
        default=[], max_length=QUOTES
    )
    draft: str | None = Field(default=None, max_length=50_000)

    @model_validator(mode="after")
    def one_of_them(self):
        if bool(self.quotes) == bool(self.draft):
            raise ValueError("Send either quotes or a draft.")
        return self


class Passage(BaseModel):
    document: str
    text: str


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


class Found(BaseModel):
    passages: list[Passage]  # best first
    held_back: list[HeldBack]
    version: int


class Piece(BaseModel):
    text: str
    checked: Checked | None  # None for the text around the quotes


class CheckedDraft(BaseModel):
    pieces: list[Piece]  # joined, they are the draft again
    quotes: int
    sentences_without_quote: int  # nothing in these was checked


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

    @api.post("/search", response_model=Found)
    def search(body: Ask, key: Key, visitor: Visitor):
        """The best passages for a question, for another AI to read. Check its quotes afterwards."""
        return engine.search(key, body.question, visitor)

    @api.post("/check", response_model=list[Checked] | CheckedDraft)
    def check(body: Check, key: Key, visitor: Visitor):
        """Does each quote stand in the documents, word for word? Uses no model and saves nothing.

        Send `quotes` for a list of results, or a `draft` for its text in pieces with the result
        of each quote. "exact" says that the words are there, not that the quote is fair."""
        if body.draft:
            return engine.check_draft(key, body.draft, visitor)
        return engine.check(key, body.quotes, visitor)

    @api.get("/requests")
    def list_requests(key: Key):
        """The latest questions, with the version, the models and the time of each step."""
        return engine.store.requests.latest(key["id"])

    @api.get("/requests/{request}", response_model=Reply)
    def show_request(request: str, key: Key):
        """The whole reply to an earlier question, as it was given."""
        return engine.replay(key["id"], request)

    return api
