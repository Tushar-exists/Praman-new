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

Upload documents and ask. Praman returns **the exact words that answer you, marked where they stand**, or says that they aren't there. It never writes an answer of its own, so it can't make one up. It can still pick the wrong words, which is why it also measures itself: [see the results](#results).

- **Switches that really switch.** Word search, meaning search, a knowledge graph, reranking, a second look. Turn one off and it doesn't run. Every reply lists the steps that did, and how long each took.
- **Versions.** Every save of the settings is a new version. Go back to an old one with a click.
- **Evals built in.** Give it questions with known answers, and see which came out right, rightly refused, not answered or wrong.
- **A limit on wrong answers.** Choose 5, 10 or 20%. Praman accepts it only when your own test proves it with 95% certainty.
- **Hidden orders are held back.** A passage that tries to give orders to the AI stays out of the search until you have read it.
- **Any language.** Ask in one language about a document in another.

## Start

With Docker:

```bash
git clone https://github.com/Tushar-exists/Praman
cd Praman
docker compose up
```

Or with [uv](https://docs.astral.sh/uv/) and Node:

```bash
uv sync
npm --prefix web ci && npm --prefix web run build
uv run python -m praman
```

Open http://localhost:8000. The first start downloads three open models, about 3 GB. After that, nothing leaves your machine. The one exception is optional: test questions and the knowledge graph are written by a language model of your choice, with your own key.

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

**MCP,** for AI tools that ask your documents directly. They can ask and list documents, and can't change anything:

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

The numbers are being measured and will be here before the release.

## Settings of the server

| Variable | Default | |
|---|---|---|
| `PRAMAN_DATA` | `data` | Where documents and keys are stored |
| `PRAMAN_HOST`, `PRAMAN_PORT` | `127.0.0.1`, `8000` | Address |
| `PRAMAN_PUBLIC` | `0` | `1` for a server open to strangers: limits visitors and deletes unused projects |
| `PRAMAN_KEEP_DAYS` | `30` | How long an unused project lives on a public server |
| `PRAMAN_KEYS_PER_DAY`, `PRAMAN_QUESTIONS_PER_MINUTE`, `PRAMAN_TESTS_PER_DAY` | `10`, `60`, `30` | Limits |
| `PRAMAN_FILES`, `PRAMAN_PASSAGES`, `PRAMAN_TEST_QUESTIONS` | `50`, `2000`, `200` | Limits for one key |
| `PRAMAN_MODEL_URL` | none | An OpenAI-style address, such as a local Ollama, for the graph and test questions |

Put HTTPS in front before you open a server to others. Behind a proxy, set `FORWARDED_ALLOW_IPS` to its address, so that each visitor gets their own limit.

## Develop

```bash
uv run python -m pytest          # stand-in models, no downloads
uv run python -m pytest -m real  # the real models
uv run python -m evals.check     # has the search become worse?
uv run python -m evals.train_confidence ask  # tries the development questions, then `fit` learns
npm --prefix web run dev         # the site, next to a running server
```

## Licence

[MIT](LICENSE). The models have their own licences: `multilingual-e5-small` MIT, `mmarco-mMiniLMv2` Apache 2.0, `xlm-roberta-large-squad2` CC BY 4.0. The sample document is NASA's press kit for Apollo 11, in the public domain. NASA has no part in this project.
