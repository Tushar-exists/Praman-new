from fastapi import APIRouter

from ..engine import Engine
from ..writer import ModelChoice
from . import Key, Owner


def routes(engine: Engine) -> APIRouter:
    api = APIRouter(tags=["Knowledge graph"])

    @api.get("/graph")
    def show_graph(key: Key, search: str = ""):
        """At most 150 things, and how many model calls a build would take now."""
        return engine.graph(key["id"], search)

    @api.get("/graph/things/{thing}")
    def show_thing(thing: int, key: Key):
        """The links of one thing, each with the passage it came from."""
        return engine.store.links.of_thing(key["id"], thing)

    @api.post("/graph", status_code=202)
    def build_graph(model: ModelChoice, key: Owner):
        """Reads the passages that are not in the graph yet, with your model key."""
        return engine.start_graph(key["id"], model)

    @api.post("/language-models")
    def list_language_models(choice: ModelChoice, key: Owner):
        """The models that your model key can use."""
        return engine.writer(choice).models()

    return api
