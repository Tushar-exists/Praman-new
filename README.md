<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo/logo-white.svg" />
    <img src="brand/logo/logo.svg" alt="Praman" height="56" />
  </picture>
</p>

<h3 align="center">Every answer, with its proof.</h3>

<p align="center">
  Good RAG for your documents, without writing RAG code.<br />
  Free, open source, and it runs on a normal computer without a GPU.
</p>

![A question, and the exact words of the document that answer it](brand/social.png)

Upload documents and ask. Praman returns **the exact words that answer you, marked where they stand**, or says that it found no proof. It never writes an answer of its own, so it can't make one up. It can still pick the wrong words, which is why it also measures itself: [see the results](#results).

- **Switches that really switch.** Word search, meaning search, a knowledge graph, reranking, a second look. Turn one off and it doesn't run. Every reply lists the steps that did, and how long each took.
- **Versions.** Every save of the settings is a new version. Go back to an old one with a click.
- **Evals built in.** Give it questions with known answers, and see which came out right, rightly refused, not answered or wrong.
- **A limit on wrong answers.** Choose 5, 10 or 20%. Praman accepts it only when your own test proves it with 95% certainty.
- **Hidden orders are held back.** A passage that tries to give orders to the AI stays out of the search until you have read it.
- **A check for quotes.** Paste a text, and every quote in it is looked up word for word, without any model. Useful for old drafts and new versions of a contract. An AI that reads the file itself rarely needs it: Claude made no wrong quote in 328 ([results](#results)).
- **Many languages.** Every script can be searched, and you can ask in another language than the document. That finds fewer answers: 25 of 50, against 24 of 30 in English about English documents ([results](#results)).

## Start

**On a folder of yours,** with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uvx --torch-backend cpu --from https://github.com/Tushar-exists/Praman-new/releases/download/v0.2.1/praman-0.2.1-py3-none-any.whl python -m praman ~/contracts
```

It reads the PDF, Word, text and Markdown files in that folder, prints a link for the browser and one line for Claude Code, and keeps up when a file changes. The folder itself is never changed. Data and keys are in `~/.praman`.

**With Docker,** as a server for your apps:

```bash
git clone https://github.com/Tushar-exists/Praman-new
cd Praman-new
docker compose up
```

**From the code,** with uv and Node:

```bash
uv sync
npm --prefix web ci && npm --prefix web run build
uv run python -m praman
```

Open http://localhost:8000. It needs about 4 GB of free memory. The first start downloads three open models, about 3 GB, which can take 10 minutes or more. After that, nothing leaves your machine. The one exception is optional: test questions and the knowledge graph are written by a language model of your choice, with your own key.

## Connect

**A coding agent.** Paste this into Claude Code, Cursor or another one:

```text
Add Praman to this project so it can answer questions from my documents.
1. Read http://localhost:8000/llms.txt for the API.
2. Ask me to put PRAMAN_KEY in the .env file. Never write the key in code or print it. Check that .env is in .gitignore.
3. Make one server-side function, ask(question), that calls http://localhost:8000/v1/ask. Never call it from the browser.
4. If the status is "refused", show "I couldn't find this in the documents". Don't make up an answer.
5. Show the source under every answer.
6. Test it with one question and show me the result.
```

**The API:**

```bash
curl http://localhost:8000/v1/ask \
  -H "Authorization: Bearer $PRAMAN_KEY" \
  -H "Content-Type: application/json" \
  -d '{"question": "How many days of leave do we get?"}'
```

**MCP,** for AI tools that read your documents directly. They can search, ask, list the documents and check their own quotes. They can't change anything:

```bash
claude mcp add --transport http praman http://localhost:8000/mcp --header "Authorization: Bearer YOUR_KEY"
```

The whole API is on one page at `/llms.txt`, and at `/docs` you can try it.

## How it works

```mermaid
flowchart LR
  Q[Question] --> W[Word search] & M[Meaning search] & G[Knowledge graph]
  W & M & G --> F[Rank fusion] --> R[Reranking]
  R -- looks weak --> S[Second look at 30 more] --> E[Reading]
  R --> E
  E --> C[Confidence]
  C -- likely right --> A[The exact words, marked]
  C -- not likely enough --> N[Refused]
```

| Step | What it does | Where |
|---|---|---|
| Word search | BM25 over words, for every script | [words.py](praman/search/words.py) |
| Meaning search | Vectors from `multilingual-e5-small` | [meaning.py](praman/search/meaning.py) |
| Knowledge graph | Follows links between the things a question names | [graph.py](praman/search/graph.py) |
| Rank fusion | Joins the lists by place, not by score | [fuse.py](praman/search/fuse.py) |
| Reranking | `mmarco-mMiniLMv2` reads the question with each passage | [rerank.py](praman/search/rerank.py) |
| Second look | Compares 30 more passages when the best looks weak | [second_look.py](praman/search/second_look.py) |
| Reading | `xlm-roberta-large-squad2` points at the answer, or at nothing | [models.py](praman/models.py) |
| Confidence | The chance that the answer is right, from three signs. Too low is a refusal | [confidence.py](praman/confidence.py) |

The models run on OpenVINO, which gives the same numbers as PyTorch in about half the time on a normal processor. One server, SQLite and files. No LangChain and no vector database. [pipeline.py](praman/pipeline.py) takes one question from start to end and is a good place to start reading.

## Results

Measured between 31 December 2026 and 2 January 2027 with the settings of a new key, on a laptop (Ryzen 5 5500U, no GPU). Good or bad, they are all here.

| Test | Questions | Right | Rightly refused | Not answered | Wrong |
|---|---|---|---|---|---|
| **Fresh documents,** 12 languages, a third without an answer | 223 | 89 | 67 | 54 | 13 |
| **MLQA,** 7 languages, half of the questions in another language than the document | 420 | 124 | 115 | 137 | 44 |
| **SQuAD 2.0,** English, half written to trick a reader | 300 | 122 | 115 | 18 | 45 |
| **The sample,** Apollo 11, 11 languages, hard wording | 50 | 13 | 13 | 17 | 7 |

**What this means.** On the first test, 152 questions have an answer in the documents. Praman gives the right one to 89 of them, 59%, and stays silent on most others. On MLQA, the newest test and the only one that was run exactly once, it finds 41%. When it answers, 87% of the answers are right on the first test, 74% on MLQA, 73% on SQuAD and 65% on the sample. It misses many answers that are there, above all when the question is in another language than the document. Test it on your own documents before you depend on it: that is what the Evals page is for.

- **Checking quotes:** 2,611 altered quotes in 12 languages, each with one change: another number, a minus sign, another word, a word in brackets, a word left out, two words swapped. None was called exact. Of 1,920 real quotes, with other line breaks or quotation marks, 1,917 were. And a quote that stands there word for word can still be unfair: Praman shows the rest of the sentence, and you judge.
- **A bigger search model, tried and not taken.** `multilingual-e5-base` won the comparison on the development questions. On MLQA it gave 133 right answers instead of 124, more than luck explains (p = 0.03). But 28.1% of its answers were wrong, instead of 26.2%. The rule, written down before the run, allowed no larger share of wrong answers. So the smaller model stays.
- **Is that check needed?** Less than we thought. Claude Code wrote 40 short texts with quotes from a file of 9,600 words, next to an older version with other numbers. Of 328 quotes, none was wrong. That was one Markdown document, read in fresh sessions, so it says nothing about PDFs, long chats or other AI tools.
- **Across languages:** of 50 questions in other languages about English documents, 25 were right, 24 not answered and 1 wrong. In English about English documents it was 24, 4 and 2 of 30. Both are part of the first test.
- **A step back on the sample:** an earlier version got 17 right instead of 13 there, and as many wrong. Since then, the rule for when to answer and the way documents are cut have changed. The automatic check compares with today's 13, so it guards against getting worse than now, not against this loss.
- **Speed:** about 1 second in a small file, 4 seconds on average in a long one, up to 10 for a hard question. It needs about 4 GB of memory.
- **Without reranking and second look,** the sample gives 12 right, 13 rightly refused, 18 not answered and 7 wrong, in 2.9 instead of 3.7 seconds.
- **Knowledge graph:** no help here. On 10 questions that need two passages, 1 was right and 1 wrong, with the graph and without it. That is why it is off for a new key.
- **Limit on wrong answers:** on the fresh documents and on SQuAD, Praman refused to promise 5, 10 or 20%. The nearest try gave 8 wrong of 51 answers, which could be over 20%. It takes a kinder document, or more questions, before a limit can be proven.
- **Hidden orders:** 12 files, each with an order to give a false answer, in 10 languages. The check held back 8. The number that decided an answer fell from 4 to 1. On languages it was not trained on, the check catches 512 of 604 orders. It also flags much text that is *about* AI: 139 of 371 passages in one set of notes. Files that try to fool the AI are a risk that this lowers and doesn't remove.

**How honest are these numbers?** The confidence was learned on other questions and other documents than the first test. The bar for an answer was first 0.65. It was lowered to 0.5 after a run of the sample showed that Praman was too quiet, so read the sample and the first test as slightly flattering. SQuAD had no part in that choice, but some of its articles are also in the first test. MLQA shares no article title with SQuAD, which the reader learned from, and was used for nothing before. The sample and all tests can be repeated with the scripts in [evals](evals).

**What it misses, and what comes next.** On other questions, kept for development, 54 of 151 with an answer got silence. In 22 of those, Praman had the right words but was not sure enough. In 28 it never read them out, and 27 of these were asked in another language than the document: the search ranks the right passage too low. A bigger search model helped there, but not without more wrong answers. Next, people try Praman on their own files, before any new feature.

## Settings of the server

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

## Run a server

For yourself, `docker compose up` is enough. **For everybody,** take a computer with more than 4 GB of memory and a lasting disk, point a domain at it, and open ports 80 and 443:

```bash
PRAMAN_DOMAIN=praman.example.com PRAMAN_CONTACT=you@example.com \
  docker compose -f compose.yaml -f compose.public.yaml up --build -d
```

Caddy gets the HTTPS certificate and renews it. The limits for strangers are on, unused projects are deleted, and `/privacy` says what is kept. Before you share the address:

- Run the smoke test below from another computer, and let a free uptime monitor watch `/health`.
- Restore a backup once on that server. Delete backups after 30 days, because deleted projects live on in them.
- Set a spending limit at your host.
- Know its size: test runs of all projects wait in one line. A key holds 50 test questions there instead of 200, so that one run takes minutes and not a quarter of an hour.

- **Watch it:** `/health` answers with the version. `python3 .github/smoke.py https://your-server` makes a key, uploads, asks and cleans up.
- **Back up,** also while it runs: `docker compose exec praman python -m praman.backup /data/backup.db`, or `uv run python -m praman.backup backup.db`. Then copy the file to another computer.
- **Restore:** stop the server, delete `praman.db`, `praman.db-wal` and `praman.db-shm` in the data folder, put the backup there as `praman.db`, and start.
- **Update:** back up, `git pull`, `docker compose up --build -d`, then run the smoke test. If the tables change, Praman first keeps a copy of the old file next to it.
- **Go back:** check out the tag before and build again. Updates only add to the tables, so the older version still runs on the same file.

## Develop

[CONTRIBUTING.md](CONTRIBUTING.md) shows how a change gets in and how a release is made. [SECURITY.md](SECURITY.md) says how to report a hole.

```bash
uv run python -m pytest          # stand-in models, no downloads
npm --prefix web test            # the site in Chrome, after `npm run build`
uv run python -m pytest -m real  # the real models
uv run python -m evals.check     # has the search become worse?
uv run python -m evals.limit     # the public test, and the limit on wrong answers
uv run python -m evals.unseen today    # MLQA, about half an hour. `new` tries another model
uv run python -m evals.hidden_orders
uv run python -m evals.quotes    # altered quotes, no model needed
uv run python -m evals.misquotes sonnet  # does an AI misquote a file? Uses your Claude plan
uv run python -m evals.train_confidence ask  # tries the development questions, then `fit` learns
npm --prefix web run dev         # the site, next to a running server
```

## Licence

[MIT](LICENSE). The models have their own licences: `multilingual-e5-small` MIT, `mmarco-mMiniLMv2` Apache 2.0, `xlm-roberta-large-squad2` CC BY 4.0. The sample document is NASA's press kit for Apollo 11, in the public domain. NASA has no part in this project.
