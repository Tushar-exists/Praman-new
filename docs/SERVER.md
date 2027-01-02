# Running a server

For yourself, `docker compose up` is enough. **For everybody,** take a computer with more than 4 GB of memory and a lasting disk, point a domain at it, and open ports 80 and 443:

```bash
PRAMAN_DOMAIN=praman.example.com PRAMAN_CONTACT=you@example.com \
  docker compose -f compose.yaml -f compose.public.yaml up --build -d
```

Caddy gets the HTTPS certificate and renews it. The limits for strangers are on, unused projects are deleted, and `/privacy` says what is kept. Before you share the address:

- Run the smoke test (under "Watch it") from another computer, and let a free uptime monitor watch `/health`.
- Restore a backup once on that server. Delete backups after 30 days, because deleted projects live on in them.
- Set a spending limit at your host.
- Know its size: test runs of all projects wait in one line. A key holds 50 test questions there instead of 200, so that one run takes minutes and not a quarter of an hour.

- **Watch it:** `/health` answers with the version. `python3 .github/smoke.py https://your-server` makes a key, uploads, asks and cleans up.
- **Back up,** also while it runs: `docker compose exec praman python -m praman.backup /data/backup.db`, or `uv run python -m praman.backup backup.db`. Then copy the file to another computer.
- **Restore:** stop the server, delete `praman.db`, `praman.db-wal` and `praman.db-shm` in the data folder, put the backup there as `praman.db`, and start.
- **Update:** back up, `git pull`, `docker compose up --build -d`, then run the smoke test. If the tables change, Praman first keeps a copy of the old file next to it.
- **Go back:** check out the tag before and build again. Updates only add to the tables, so the older version still runs on the same file.

## Settings

| Variable | Default | |
|---|---|---|
| `PRAMAN_DATA` | `data` | Where documents and keys are stored |
| `PRAMAN_HOST`, `PRAMAN_PORT` | `127.0.0.1`, `8000` | Address |
| `PRAMAN_PUBLIC` | `0` | `1` for a server open to strangers: limits visitors and deletes unused projects |
| `PRAMAN_CONTACT` | none | An email address or a link, shown on the privacy page |
| `PRAMAN_WAITING` | `8` | Questions and files that are worked on or wait at once. Past that, the server says it is busy |
| `PRAMAN_KEEP_DAYS` | `30` | How long an unused project lives on a public server |
| `PRAMAN_KEYS_PER_DAY`, `PRAMAN_UPLOADS_PER_HOUR`, `PRAMAN_QUESTIONS_PER_MINUTE`, `PRAMAN_TESTS_PER_DAY` | `10`, `60`, `60`, `30` | Limits |
| `PRAMAN_FILES`, `PRAMAN_PASSAGES`, `PRAMAN_TEST_QUESTIONS` | `50`, `2000`, `200` | Limits for one key |
| `PRAMAN_MODEL_URL` | none | An OpenAI-style address, such as a local Ollama, for the graph and test questions |

Behind a proxy of your own, set `FORWARDED_ALLOW_IPS` to its address, so that each visitor gets their own limit.
