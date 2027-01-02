"""Puts the API, the MCP address and the site on one server."""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from . import __version__, sample
from .config import Config
from .engine import DAY, Engine
from .mcp_server import McpApp
from .models import Models
from .problem import Problem
from .routes import ask, documents, graph, keys, tests
from .store import Store
from .writer import PROVIDERS

DOCS = ("/docs", "/redoc")  # FastAPI loads these pages' scripts from another server
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}
ONLY_OURS = (  # the browser refuses any script, picture or connection from somewhere else
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)
LLMS_TXT = Path(__file__).with_name("llms.txt")


def create_app(engine: Engine) -> FastAPI:
    config, mcp = engine.config, McpApp(engine)

    @asynccontextmanager
    async def lifespan(_):
        async def every_day():
            while True:
                await asyncio.to_thread(engine.tidy)
                await asyncio.sleep(DAY)

        tidying = asyncio.create_task(every_day())
        async with mcp.running():
            yield
        tidying.cancel()

    app = FastAPI(title="Praman", version=__version__, lifespan=lifespan)
    app.state.engine = engine
    for part in (keys, documents, ask, tests, graph):
        app.include_router(part.routes(engine), prefix="/v1")

    @app.exception_handler(Problem)
    def explain(_, problem: Problem):
        return JSONResponse({"detail": problem.message}, problem.status)

    @app.middleware("http")
    async def protect(request: Request, go_on):
        reply = await go_on(request)
        reply.headers.update(HEADERS)
        if request.url.scheme == "https":
            reply.headers["Strict-Transport-Security"] = "max-age=31536000"
        if not request.url.path.startswith(DOCS):
            reply.headers["Content-Security-Policy"] = ONLY_OURS
        return reply

    @app.get("/v1/about", tags=["Server"])
    def about():
        """What this server allows, for the site."""
        return {
            "public": config.public,
            "contact": config.contact or None,
            "keep_days": config.keep_days if config.public else None,
            "files": config.files,
            "passages": config.passages,
            "providers": [*PROVIDERS, *(["own"] if config.model_url else [])],
        }

    @app.get("/v1/sample", tags=["Server"])
    def show_sample():
        """The key of the sample project, and what the home page draws."""
        return sample.picture()

    @app.get("/health", tags=["Server"])
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/llms.txt", include_in_schema=False)
    def llms_txt(request: Request):
        text = LLMS_TXT.read_text(encoding="utf-8")
        return PlainTextResponse(text.replace("PRAMAN_URL", str(request.base_url).rstrip("/")))

    app.router.routes.extend([Route("/mcp", mcp), Route("/mcp/", mcp)])
    if config.site.exists():
        _add_site(app, config.site)
    return app


class _Assets(StaticFiles):
    """Their names change with their content, so a browser may keep them for good."""

    def file_response(self, *args, **kwargs):
        reply = super().file_response(*args, **kwargs)
        reply.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return reply


def _add_site(app: FastAPI, site: Path) -> None:
    # Only these are made smaller: a packed reply of the API could give away a secret by its size.
    app.mount("/assets", GZipMiddleware(_Assets(directory=site / "assets"), compresslevel=6))

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        """The site is one page that reads the address itself."""
        if path.startswith("v1/"):
            raise Problem(404, "There is no such address.")
        file = (site / path).resolve()
        inside = file.is_relative_to(site.resolve()) and file.is_file()
        if inside and file.name != "index.html":
            return FileResponse(file)
        # The page names the newest assets, so the browser asks for it each time.
        return FileResponse(site / "index.html", headers={"Cache-Control": "no-cache"})


def start(config: Config) -> FastAPI:
    """With the real models. The sample still has to be installed."""
    for chatty in ("httpx", "bm25s"):
        logging.getLogger(chatty).setLevel(logging.WARNING)
    return create_app(Engine(config, Store(config), Models.load()))
