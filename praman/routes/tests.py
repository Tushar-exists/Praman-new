from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from ..engine import Engine
from ..problem import Problem
from ..writer import ModelChoice
from . import Key, Owner
from .ask import Question


class NewQuestion(BaseModel):
    question: Question
    answer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


class NewQuestions(BaseModel):
    questions: list[NewQuestion] = Field(min_length=1, max_length=200)


def routes(engine: Engine) -> APIRouter:
    api, tests = APIRouter(tags=["Tests"]), engine.store.tests

    @api.get("/questions")
    def list_questions(key: Key):
        return tests.questions(key["id"])

    @api.post("/questions", status_code=201)
    def add_questions(body: NewQuestions, key: Owner):
        """Leave out the answer when the documents don't have it. Then refusing is right."""
        added = [(new.question, new.answer or None) for new in body.questions]
        engine.add_questions(key["id"], added, "you")
        return tests.questions(key["id"])

    @api.post("/questions/write", status_code=202)
    def write_questions(model: ModelChoice, key: Owner):
        """A language model writes them, with your key. The key is used for this job only."""
        return engine.start_writing(key["id"], model)

    @api.delete("/questions/{question}", status_code=204)
    def delete_question(question: int, key: Owner):
        if not tests.delete(key["id"], question):
            raise Problem(404, "There is no such question.")

    @api.get("/runs")
    def list_runs(key: Key):
        """Every test run with its score. `fresh` is the one that still holds, if there is one."""
        fresh = engine.fresh_run(key["id"])
        return {"runs": tests.runs(key["id"]), "fresh": fresh and fresh["id"]}

    @api.post("/runs", status_code=202)
    def start_run(key: Owner):
        """Tries the active version on every test question."""
        return engine.start_test(key["id"])

    @api.get("/runs/{run}")
    def show_run(run: int, key: Key):
        return tests.outcomes(key["id"], run)

    @api.get("/suggestion")
    def show_suggestion(key: Key):
        return tests.suggestion(key["id"])

    @api.post("/suggestion", status_code=202)
    def start_suggestion(key: Owner):
        """Compares ready-made settings on one half of the questions."""
        return engine.start_suggestion(key["id"])

    @api.get("/jobs")
    def list_jobs(key: Key):
        return engine.jobs.of(key["id"])

    @api.delete("/jobs/{job}", status_code=204)
    def cancel_job(job: str, key: Owner):
        if not engine.jobs.cancel(key["id"], job):
            raise Problem(404, "There is no such job.")

    return api
