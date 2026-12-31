import re

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool

from ..engine import Engine
from ..problem import Problem
from . import Key, Owner, Visitor

MAX_BYTES = 10_000_000
MISSING = Problem(404, "There is no such document.")


def routes(engine: Engine) -> APIRouter:
    api, documents = APIRouter(tags=["Documents"]), engine.store.documents

    @api.get("/documents")
    def list_documents(key: Key):
        return documents.all(key["id"])

    @api.post("/documents", status_code=201)
    async def upload_document(request: Request, name: str, key: Owner, visitor: Visitor):
        """The body is the file itself: PDF, Word (.docx), text or Markdown.

        The same name replaces a file."""
        name = re.sub(r"\s+", " ", name).strip()[:120]
        if not name:
            raise Problem(422, "Give the file a name.")
        engine.count_upload(visitor)
        raw = bytearray()
        async for part in request.stream():
            raw += part
            if len(raw) > MAX_BYTES:
                raise Problem(413, f"Files can be up to {MAX_BYTES // 1_000_000} MB.")
        return await run_in_threadpool(engine.add_document, key["id"], name, bytes(raw))

    @api.get("/documents/changes")
    def list_changes(key: Key):
        return documents.changes(key["id"])

    @api.get("/documents/{document}/orders")
    def list_orders(document: int, key: Key):
        """Passages that seem to give orders to an AI. They are left out of every search."""
        return documents.orders(key["id"], document)

    @api.post("/documents/{document}/trust", status_code=204)
    def trust_document(document: int, key: Owner):
        """Search those passages after all."""
        if not documents.trust(key["id"], document):
            raise MISSING

    @api.delete("/documents/{document}", status_code=204)
    def delete_document(document: int, key: Owner):
        if not documents.delete(key["id"], document):
            raise MISSING

    return api
