from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from ..engine import Engine
from . import Key, Visitor

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Ask(BaseModel):
    question: Question


def routes(engine: Engine) -> APIRouter:
    api = APIRouter(tags=["Ask"])

    @api.post("/ask")
    def ask(body: Ask, key: Key, visitor: Visitor):
        """The exact words that answer the question, with their source, or "refused"."""
        return engine.ask(key, body.question, visitor)

    @api.get("/requests")
    def list_requests(key: Key):
        """The latest questions, with the version, the models and the time of each step."""
        return engine.store.requests.latest(key["id"])

    return api
