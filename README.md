# Praman

**Under construction.** A free, open-source way to add RAG to an app or an AI tool: upload documents, switch retrieval techniques on and off, and see how often the answers are right.

The plan and the build steps are in [CLAUDE.md](CLAUDE.md). How the present engine works is in [docs/DESIGN.md](docs/DESIGN.md).

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q                        # no model downloads
python -m praman serve           # http://127.0.0.1:8000/docs, downloads about 2 GB the first time
```

MIT licence
