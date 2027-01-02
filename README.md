<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo/logo-white.svg" />
    <img src="brand/logo/logo.svg" alt="Praman" height="56" />
  </picture>
</p>

<h3 align="center">Every answer, with its proof.</h3>

<p align="center">
  Ask your documents. Get the exact words that answer you, marked where they stand, or an honest "not found".<br />
  Free, open source, and it runs on a normal computer without a GPU.
</p>

<p align="center"><img src="brand/demo.gif" width="100%" alt="Praman answers a question with the marked words of a document, refuses one that the document can't answer, drops a step when it is switched off, and shows its test results" /></p>

<p align="center"><sub>The real product, filmed. Only the waiting time is cut.</sub></p>

Praman never writes an answer of its own, so it can't make one up. It can still pick the wrong words, so it measures itself, and the bad numbers are here too:

| Test | Questions | Right | Rightly refused | Not answered | Wrong |
|---|---|---|---|---|---|
| **Fresh documents,** 12 languages, a third without an answer | 223 | 89 | 67 | 54 | 13 |
| **MLQA,** 7 languages, half of the questions in another language than the document | 420 | 116 | 118 | 158 | 28 |
| **SQuAD 2.0,** English, half written to trick a reader | 300 | 115 | 113 | 26 | 46 |
| **The sample,** Apollo 11, 11 languages, hard wording | 50 | 11 | 14 | 16 | 9 |

**Against plain RAG.** The same 943 questions of the first three tests, the same search model, the best 5 passages, and Claude Haiku 5.5 to answer:

| | Right | Wrong | Share of answers that are wrong | Needs a language model |
|---|---|---|---|---|
| **Praman** | 320 | **87** | 21% | **No** |
| **Plain RAG** | **421** | 144 | 25% | Yes |
| **Plain RAG, told to stay silent when in doubt** | 392 | 93 | **19%** | Yes |

**If you can use a language model, it answers better.** Praman's case is that it needs none: it runs on a normal processor, sends nothing away and costs nothing for each question. [How this was measured](docs/RESULTS.md#against-plain-rag).

**Where it loses answers:** on the fresh documents the search puts the right passage among its first 5 for 94% of the questions where we know it, but only 59% of all are answered right. Most of the rest is lost in reading, or Praman had the right words and didn't trust them. And about one answer in five is wrong over the three large tests, so read the proof before you rely on it. [All results, and how honest they are](docs/RESULTS.md).

## Run it

**On a folder of yours,** with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uvx --torch-backend cpu --from https://github.com/Tushar-exists/Praman-new/releases/download/v0.3.1/praman-0.3.1-py3-none-any.whl python -m praman ~/contracts
```

It reads the PDF, Word, text and Markdown files in that folder, prints a link for the browser and one line for Claude Code, and keeps up when a file changes. The folder itself is never changed. Data and keys are in `~/.praman`. If Windows says that Application Control blocked a file, use Docker instead.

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
  Q[Question] --> W[Word search] & M[Meaning search]
  W & M --> F[Rank fusion] --> R[Reranking]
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
| Rank fusion | Joins the lists by place, not by score. A rare shared word counts for more | [fuse.py](praman/search/fuse.py) |
| Reranking | `mmarco-mMiniLMv2` reads the question with each passage | [rerank.py](praman/search/rerank.py) |
| Second look | Compares 30 more passages when the best looks weak | [second_look.py](praman/search/second_look.py) |
| Reading | `xlm-roberta-large-squad2` points at the answer, or at nothing | [models.py](praman/models.py) |
| Confidence | The chance that the answer is right, from four signs. Too low is a refusal | [confidence.py](praman/confidence.py) |

The models run on OpenVINO, which gives the same numbers as PyTorch in about half the time on a normal processor. One server, SQLite and files. No LangChain and no vector database. [pipeline.py](praman/pipeline.py) takes one question from start to end and is a good place to start reading.

## What else is in it

- **Switches that really switch.** Turn a technique off and it doesn't run. Every reply lists the steps that did, and how long each took. Every save of the settings is a new version, and you can go back to an old one.
- **Evals built in.** Give it questions with known answers, and see which came out right, rightly refused, not answered or wrong.
- **A limit on wrong answers.** Choose 5, 10 or 20%. Praman accepts it only when your own test proves it with 95% certainty.
- **Hidden orders are held back.** A passage that tries to give orders to the AI stays out of the search until you have read it. Not all of them are found.
- **A check for quotes.** Paste a text, and every quote in it is looked up word for word, without any model.
- **An experiment: a knowledge graph** that follows links between the things a question names ([graph.py](praman/search/graph.py)). On 10 questions that need two passages it made no difference: 1 right and 1 wrong, with it and without. So it is off for a new key.

## The 9 wrong answers of the sample

The sample is the first thing you can try yourself, so here is each of its wrong answers:

| Asked | Praman said | The press kit says | What went wrong |
|---|---|---|---|
| How was the third rocket stage going to be kept from hitting the Moon? | "slingshot" trajectory | Leftover propellant is "vented through the engine bell" | The right sentence, but the result instead of the way |
| How long will the crew be kept isolated? | 2 hours and 40 minutes | 21 days | A length of time, but of the walk on the Moon |
| Which company made the camera that broadcasts the first steps? | Apollo | Westinghouse Electric Corp. | A name, but not of a company |
| Can the descent stage fly back through Earth's air? | Launch abort landing areas | It is "incapable of reentering" | A question for yes or no. Praman can only point at words |
| *In French:* do scientists agree on the origin of the Moon? | no agreement | "There is still no agreement among scientists" | Right for a person. Our scoring finds it too short |
| *In German:* how tall is the whole lunar module? | 20 feet | 22 feet 11 inches | The height of something else |
| *In Russian:* how many watts does the solar array of the seismic instrument give? | 15- | 34 to 46 watts | The heaters of the same instrument, which use 15 watts, cut off in the middle |
| How much does the fully fuelled Saturn V weigh at liftoff? | 9,088,419 pounds | Nothing about the total | That is the thrust of the first stage, also in pounds |
| *In Hindi:* who will be the flight directors? | Commander Armstrong | Nothing | A person, for a question about people |

Two of the nine have no answer in the document, one is right for a person, and most others took something of the right kind from the wrong place. The reader sees that the words fit the question, and not always that they answer it. That is the next thing to improve.

## More

- [All results](docs/RESULTS.md): the search by itself, languages, quotes, hidden orders, the limit, speed.
- [Running a server](docs/SERVER.md): for yourself or for everybody, with settings, backups and updates.
- [How AI was used](docs/AI.md) to build this, and how its work was checked.

## Develop

[CONTRIBUTING.md](CONTRIBUTING.md) shows how a change gets in and how a release is made, and [How AI was used](docs/AI.md) who decided what. [SECURITY.md](SECURITY.md) says how to report a hole.

```bash
uv run python -m pytest          # stand-in models, no downloads
npm --prefix web test            # the site in Chrome, after `npm run build`
uv run python -m pytest -m real  # the real models
uv run python -m evals.check     # has the search become worse?
uv run python -m evals.limit     # the public test, and the limit on wrong answers
uv run python -m evals.unseen today    # MLQA, about half an hour. `new` tries another model
uv run python -m evals.recall fresh    # the search by itself. Also runs on GitHub: Actions, Measure
uv run python -m evals.hidden_orders
uv run python -m evals.baseline report strict data/exam/0.3.0  # plain RAG, after unpacking evals/answers.zip
uv run python -m evals.quotes    # altered quotes, no model needed
uv run python -m evals.misquotes sonnet  # does an AI misquote a file? Uses your Claude plan
uv run python -m evals.train_confidence ask  # tries the development questions, then `fit` learns
npm --prefix web run dev         # the site, next to a running server
```

## Licence

[MIT](LICENSE). The models have their own licences: `multilingual-e5-small` MIT, `mmarco-mMiniLMv2` Apache 2.0, `xlm-roberta-large-squad2` CC BY 4.0. The sample document is NASA's press kit for Apollo 11, in the public domain. NASA has no part in this project. The questions in `evals/answers.zip` come from SQuAD, XQuAD and MLQA, and are shared under CC BY-SA 4.0.
