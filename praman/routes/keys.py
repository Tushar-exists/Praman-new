from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from ..engine import Engine
from ..problem import Problem
from ..settings import Switches
from . import Key, Owner, Visitor


class NewKey(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def routes(engine: Engine) -> APIRouter:
    api, keys = APIRouter(tags=["Keys and settings"]), engine.store.keys

    @api.post("/keys", status_code=201)
    def create_key(body: NewKey, visitor: Visitor):
        """The key is shown once. Only its hash is stored."""
        return engine.create_key(body.name, visitor)

    @api.get("/key")
    def show_key(key: Key):
        return key

    @api.post("/key/rotate")
    def rotate_key(key: Owner):
        """A new secret for the same project. The old one stops working at once."""
        return {"key": keys.rotate(key["id"])}

    @api.delete("/key", status_code=204)
    def delete_key(key: Owner):
        """Deletes the key with its documents, tests and history."""
        keys.delete(key["id"])

    @api.post("/settings", status_code=201)
    def save_settings(switches: Switches, key: Owner):
        """Saves a new version and makes it the active one."""
        return engine.save_settings(key["id"], switches)

    @api.get("/versions")
    def list_versions(key: Key):
        return keys.versions(key["id"])

    @api.post("/versions/{number}/use")
    def use_version(number: int, key: Owner):
        if not keys.use_version(key["id"], number):
            raise Problem(404, "There is no such version.")
        return {"version": number}

    @api.get("/limits")
    def show_limits(key: Key):
        """What each limit on wrong answers would do, from the latest test of the active version."""
        return engine.limits(key["id"])

    return api
