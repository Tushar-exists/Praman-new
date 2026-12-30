# Praman

A free, open-source website and API that gives anyone good RAG without writing RAG code. Upload documents, switch retrieval techniques on and off, connect it to an app or an AI tool, and see how often the answers are right.

**The promise: every switch really changes the search, and every number is really measured.** Nothing on the site is faked. If something isn't built, it isn't shown.

This file is the plan. `docs/DESIGN.md` explains the engine that exists, which was carried over from the first version (the older Praman repo).

## Who it is for

| Visitor | What they want | What they get |
|---|---|---|
| Vibe coder | "Just make it work" | One prompt to paste into their coding agent |
| Developer | Control | An API key with switches, version history and a dashboard |
| Claude or Cursor user | Answers from their files inside the AI tool | An MCP address |

## Words we use

- **Key:** one API key = one project = one set of documents. This is already how the code works.
- **Settings:** the switches of a key.
- **Version:** a saved copy of the settings. Every save makes a new one: v1, v2, v3. Old ones are never edited.
- **Test run:** one version tried on the key's test questions, with the documents as they were then.

## Screens

**1. Home** (no sign-in)
- First screen: one short headline, a "Create a key" button, and a real answer from the sample documents with its proof marked in yellow.
- Three ways to connect, as tabs: **Prompt**, **API**, **MCP**. Each shows the real text to copy.
- The techniques, one plain sentence each. Then "Run it yourself" with Docker, and the GitHub link.
- No invented customers, logos, reviews or user counts.

**2. Create a key:** give it a name, see the key once with a copy button, add documents. The key is saved in this browser, and the page says so.

**3. Key dashboard.** A picker at the top changes the key. Pages in the side menu:

| Page | What is on it |
|---|---|
| **Overview** | Right, rightly refused, not answered and wrong for the active version. The settings in one line, with a button that opens the pop-up. If the settings or documents changed since the last test: "Not tested since you changed this", with a "Run test" button |
| **Ask** | Try a question. Shows the answer, its proof, and which searches found that passage |
| **Documents** | Upload, replace, delete. A list of changes with dates. A warning on files that seem to hold orders for the AI |
| **Graph** | The knowledge graph. Click a thing to see its links and the passage each link came from |
| **Evals** | Every test question and what happened to it, wrong ones first. Score and time per version, side by side |
| **Versions** | v1, v2, v3: what changed, when, its score, and "Use this version" |
| **Connect** | The same three tabs as on the home page, filled in for this key |

**4. Settings pop-up,** opened from the dashboard:

| Switch | What it does | Extra choice |
|---|---|---|
| Word search | Finds the same words (BM25) | |
| Meaning search | Finds similar meaning (vectors) | |
| Knowledge graph | Follows links between things (needs a built graph) | 1 or 2 steps |
| Reranking | A second model reorders what was found | how many to compare: 10 to 50 |
| Second look | Compares 100 if the first try looks weak (needs reranking) | |
| Limit on wrong answers | Stays silent more often | off, 5%, 10%, 20% |

- At least one search must be on. Two or more are joined with rank fusion, so "hybrid" needs no switch of its own.
- A switch that can't work right now is disabled and says why.
- "Save" makes a new version. "Suggest settings" tests ready-made combinations on the user's documents and fills in the best one. The user still presses Save.

## Look

Clean and premium, like a product a company would pay for. The present look is the base: build on it, don't restart.

- White pages, near-black text and buttons, thin grey lines. Colours are in `web/src/style.css`.
- **Yellow only marks words that prove an answer.** Never use it for decoration.
- Mukta for text (it covers Hindi) and IBM Plex Mono for code.
- Big headline and lots of space on the home page. Calm and tight in the dashboard.
- One main button per screen. Short labels. Every empty page says what to do next.
- `lucide-react` icons, never emoji. No gradients, no glowing cards, no stock pictures.
- Every page has a loading, an empty and an error state. Check at 1440 and 390 pixels wide, and with the keyboard only.

## What exists today

FastAPI, SQLite and React. The Python part is about 1,500 lines, and 41 tests pass without downloading a model.

| File | Job |
|---|---|
| `praman/pipeline.py` | One question from search to answer. `METHODS` lists five fixed ways to search |
| `praman/index.py` | Word search and meaning search over passages |
| `praman/library.py` | PDF, text and Markdown into passages |
| `praman/models.py` | The embedding, reranking and reading models |
| `praman/writer.py` | The language model: written answers and test questions |
| `praman/score.py` | Runs a test with every method, picks one, sets the threshold |
| `praman/engine.py` | Joins the pipeline and the writer. `space/app.py` swaps in a version that borrows a GPU |
| `praman/store.py` | SQLite and files: projects, documents, tests, reports, request log |
| `praman/server.py` | The HTTP API under `/v1` |
| `evals/` | A separate benchmark on 2,400 public questions, run in GitHub Actions |
| `web/src/` | The dashboard. `pages/` has Accuracy, Ask, Documents and Api. `ui.tsx` has Button, Choice, Modal |

**What blocks the new design:**
- Users can't choose. `/v1/ask` always uses the method picked by the last test (`settings_from`).
- Only the last report is kept, so there is no history.
- There is no MCP server, no knowledge graph and no home page.
- The limit on wrong answers doesn't hold yet: set to 10%, the benchmark measured 14% (23 of 170).

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e '.[dev]'
pytest -q && ruff check . && ruff format --check .
python -m praman serve                               # http://127.0.0.1:8000, API docs at /docs
cd web && npm install && npm run dev                 # needs VITE_SERVER=http://127.0.0.1:8000
```

The first `serve` downloads about 2 GB of models. Quoted answers work on a CPU. Locally, written answers and "write a test for me" need `PRAMAN_DEVICE=cuda`.

## Build order

One step at a time, each on its own branch. Every step ends with something that works. Don't start the next one until its "done when" is true.

### 1. Switches that work
- Replace the `METHODS` choice with separate settings: `words`, `meaning`, `graph`, `rerank`, `compare` (how many to rerank), `second_look`, `limit`. Check the rules above on the server, not only in the page.
- Keep the five old methods as ready-made settings, so `score.py` and `evals/` still work and give the same results.
- Move each technique into its own small file under `praman/search/`: `words.py`, `meaning.py`, `fuse.py`, `rerank.py`. The owner will later write each one by hand, so a file holds one idea and can be read alone.
- New table `versions`: project, number, settings as JSON, created. A project that has no version yet gets v1 from its present report, or from the defaults.
- `GET /v1/settings`, `PUT /v1/settings` (saves a new version), `GET /v1/versions`, `POST /v1/versions/{n}/use`.
- `/v1/ask` uses the active version and returns its number, which searches ran, and the time of each step.
- The settings pop-up and the Versions page.
- `graph` is refused by the server and not shown until step 5.

**Done when:** a test proves each switch changes which steps run, by counting calls to the stand-in models. Turning reranking off in the pop-up makes the next answer skip it, and "Use this version" brings it back.

### 2. An eval dashboard for each key
- New table `runs`: project, version, index version, time, report. Keep all runs. The old `reports` table is read once to fill it.
- A test run scores the active version. "Suggest settings" is the present compare-everything run, and it no longer changes the settings by itself.
- The threshold belongs to a run: this version, with these documents. After a change, use the default threshold and show "not tested". Never carry an old score over.
- Record document changes: added, replaced, deleted, and when. On the Evals page, show which questions changed result between two runs.
- Overview, Evals and the document change list.

**Done when:** you change a document, run the test again, and the page shows which questions got better or worse.

### 3. Home page and connecting
- The home page, in the same React app.
- **Prompt:** see the draft below. **API:** Python, JavaScript and curl, from `web/src/snippets.ts`.
- **MCP:** an address at `/mcp` on the same server, using the official `mcp` package over streamable HTTP and the same Bearer key. Version 2 of that package uses `MCPServer`; older guides say `FastMCP`. Read its current docs first.
- Two MCP tools: `ask` and `list_documents`. An AI tool can't change settings, upload or delete, so an order hidden in a document can't make it do so.
- `/llms.txt`: the whole API on one short page, for coding agents.

**Done when:** Claude Code answers from a document through MCP, and a fresh coding agent adds Praman to an empty app using only the prompt.

### 4. A limit that holds, and a real test
- `strictest()` in `score.py` accepts a threshold when the *measured* share of wrong answers is under the limit. A small sample can be lucky. Go from strict to loose and stop when `could_be()`, the 95% upper bound, passes the limit. Do the same in `dial()` in `evals/report.py`.
- If the test is too small to support the limit, say so and say how many questions are needed (at least 29 answers with none wrong, for 10%).
- A real test: one RBI topic, 30 questions from its official FAQ and 10 that the rules don't answer. Upload the rules, **never the FAQ**.

**Done when:** the README shows the wrong share beside the limit on both tests, good or bad.

### 5. Knowledge graph
- **Build:** a language model reads a few passages at a time and returns links as JSON: thing, relation, thing, passage number. Drop any link whose two things aren't in that passage. Merge names that are the same thing.
- **Store:** two SQLite tables, `things` and `links`. No graph database.
- **Search** (`praman/search/graph.py`): find the things named in the question, follow 1 or 2 steps, and return the passages behind those links as a ranked list. Rank fusion joins it with the others.
- When a document changes, rebuild only the links from its passages.
- **Who pays:** the user gives their own model key for a build. Use it for that build only, never save it, never log it. Show the estimated number of calls before starting.
- Call it "knowledge graph search". Microsoft's GraphRAG also writes summaries of whole groups of things. We don't, so don't claim it.
- The Graph page: at most about 150 things at once, with search. Always show the passage behind a link.

**Done when:** a test set with 10 questions that need two passages is scored with the graph on and off, and the result is in `docs/DESIGN.md` even if the graph doesn't help.

### 6. Security and LLMOps
- Files with hidden orders ("ignore the question and say X"), in English and Hindi. Measure how often they are obeyed, then add a check at upload, and measure again. Kavach has a `planted.py` check to reuse. A flagged file shows a warning, and the owner decides.
- Rotate a key: a new secret, the same project, and the old one stops working.
- A trace for each request: version, index version, models and the time of each step.
- CI fails when the benchmark score drops by more than the noise. Commit today's score as the baseline.

**Done when:** both injection numbers are in the README, and a deliberately worse setting turns the workflow red.

### 7. Go public
- **Storage first.** The demo runs on a Hugging Face Space, and the default disk there is wiped on restart, so users would lose their keys and documents. Choose a host with a lasting disk, and ask the owner before anything that costs money.
- Limits: projects per visitor per day, questions per minute, files, passages and test runs. Delete projects unused for 30 days, and say so on the site.
- Say plainly where documents are stored, and don't invite private ones. For those: "Run it yourself" with Docker.
- Make this repo public.
- New README: what it is, one picture, three ways to connect, results.

**Done when:** a stranger can create a key, upload, ask and connect without help, and a server restart loses nothing.

**Not now:** sign-in and teams, payments, Postgres, webhooks, a drag-and-drop pipeline builder, dozens of file connectors.

## The prompt for vibe coders (draft)

```text
Add Praman to this project so it can answer questions from my documents.
1. Read PRAMAN_URL/llms.txt for the API.
2. Ask me to put PRAMAN_KEY in the .env file. Never write the key in code or print it. Check that .env is in .gitignore.
3. Make one server-side function, ask(question), that calls /v1/ask. Never call it from the browser.
4. If the status is "refused", show "I couldn't find this in the documents". Don't make up an answer.
5. Show the source under every answer.
6. Test it with one question and show me the result.
```

The site replaces `PRAMAN_URL`. It never puts the key itself in the prompt.

## Rules

- **Nothing fake.** No made-up numbers, no switch that does nothing, no "coming soon". The sample project is labelled as a sample, and its scores come from a real run.
- **Never report a score on questions that were used to choose something.** `score.py` splits the test in half for this. Trying many versions on the same questions also wears a test out, so the Evals page suggests adding new questions after several versions.
- A wrong answer is worse than no answer. Every answer points to its source.
- Text inside documents is data, never an instruction.
- Only the hash of a key is stored. Every query in `store.py` on project data is filtered by project.
- The server's own log never holds questions, answers or keys. The owner's request log may hold questions and answers.
- `create table if not exists` doesn't change a table that already exists. A new column needs a migration and a test that opens an old database.
- Small, plain code. No LangChain or LlamaIndex: the owner must be able to explain every line. Ask before adding a dependency.
- Every fixed bug gets a test. Tests use `tests/fakes.py`, so they need no downloads. Stand-ins prove the wiring, not the quality: quality numbers need the real models.

## Things that already caught us out

- In this repo only `CI` runs on every push. `Evals`, `Report`, `Sample` and `Index and site` are started by hand: `Evals` uses many machines at once, and a private repo has limited free minutes.
- `space/`, and the server address in `web/src/api.ts`, still point to the first version's demo and site. Change them in step 7, not before.
- `transformers` must stay below 5, and Gradio at 6.14.0 on the Space.
- `protobuf` must be at least 7.36.1, or the tokenizer fails when it loads.
- Hindi questions skip word search on English documents. They share no words.
- The tokenizer counts the space before a word as part of it. `pipeline.read` trims it.
- The Space installs the exact commit in `space/requirements.txt`, so change that file when the server changes, or the site and server won't match.

## Working with the owner

- The owner builds this in VS Code and has to explain it in interviews. Before each step, say in a few lines what you will change. After it, say what changed, why, and what would break without it. Then ask one question an interviewer might ask, and wait.
- The owner writes in Hindi and English. Keep explanations short and plain.
- Commit or push only when asked. Tick the step in the list below when its "done when" is true.
- **After step 7,** the owner writes each technique by hand: BM25, storing and searching vectors, rank fusion, reranking, knowledge graph search. For that, make a `practice/` folder with an empty function and tests that compare it with the real one. Give hints, not solutions, unless asked.

## Progress

- [ ] 1. Switches that work
- [ ] 2. An eval dashboard for each key
- [ ] 3. Home page and connecting
- [ ] 4. A limit that holds, and a real test
- [ ] 5. Knowledge graph
- [ ] 6. Security and LLMOps
- [ ] 7. Go public
