# Praman

A free, open-source website and API that gives anyone good RAG without writing RAG code. Upload documents, switch retrieval techniques on and off, connect it to an app or an AI tool, and see how often the answers are right.

**The promise: every switch really changes the search, and every number is really measured.** Nothing on the site is faked. If something isn't built, it isn't shown.

This file is the plan. Steps 1 to 6 are built, and "Progress" at the end says what is left.

## Who it is for

| Visitor | What they want | What they get |
|---|---|---|
| Vibe coder | "Just make it work" | One prompt to paste into their coding agent |
| Developer | Control | An API key with switches, version history and a dashboard |
| Claude or Cursor user | Answers from their files inside the AI tool | An MCP address |

## Words we use

- **Key:** one API key = one project = one set of documents.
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
| **Check quotes** | Paste a text. Every quote in it is looked up word for word, and what differs is shown. Says how many sentences have no quote |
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
| Second look | Compares 30 more if the first try looks weak (needs reranking) | |
| Limit on wrong answers | Stays silent more often | off, 5%, 10%, 20% |

- At least one search must be on. Two or more are joined with rank fusion, so "hybrid" needs no switch of its own.
- A switch that can't work right now is disabled and says why.
- "Save" makes a new version. "Suggest settings" tests ready-made combinations on the user's documents and fills in the best one. The user still presses Save.

## Look

Clean and premium, like a product a company would pay for. It must not look like a side project.

- White pages, near-black text and buttons, thin grey lines.
- **Yellow only marks words that prove an answer.** Never use it for decoration.
- A tight sans for text and IBM Plex Mono for code. Compare Inter with one other font on the real headline, then choose. Other scripts use the system's fonts. Tight letter spacing only on Latin text, and `dir="auto"` on user text.
- Big headline and lots of space on the home page. Calm and tight in the dashboard.
- One main button per screen. Short labels. Every empty page says what to do next.
- **One memorable picture, on the home page only, in plain three.js:** every passage of the sample document is a small tile. A question runs, the tiles reorder, and the proof turns yellow. Turning reranking off reorders them again, and a question with no answer ends in "refused". Everything comes from recorded real runs.
- It loads after the headline, draws only while something moves, and has a still picture for reduced motion or no WebGL. The question, answer and proof are also real HTML.
- No component or animation library: three, Tailwind, CSS transitions and the native `<dialog>`.
- `lucide-react` icons, never emoji. No gradients, no glowing cards, no stock pictures.
- Every page has a loading, an empty and an error state. Check at 1440 and 390 pixels wide, and with the keyboard only.

## How it is built

Python with FastAPI, SQLite and files for storage, React with Tailwind for the site. One server, no other services to set up.

```text
praman/
  server.py      the HTTP API under /v1
  store.py       keys, settings versions, documents, tests, runs, request log
  documents.py   PDF, Word, text and Markdown into passages that never cross a heading
  confidence.py  the chance that an answer is right, from four signs
  orders.py      finds text that gives orders to the AI, and holds back only those sentences
  search/        one small file per technique: words, meaning, fuse, rerank, second_look, graph
  quotes.py      looks up a quote word for word, and says what differs. No model
  pipeline.py    one question, from the settings to an answer with its proof
  evals.py       test questions and scores
  mcp_server.py  the MCP address
  folder.py      `python -m praman FOLDER`: keeps a folder of this computer searchable
  pdf_file.py    reads a PDF in a process of its own, with a time limit
  backup.py      copies the database while the server runs
web/             the site: home page and dashboard
tests/           stand-in models, so the tests need no downloads
docs/            all results, running a server, how AI was used
web/e2e/         the site in a real browser, on the same stand-ins
compose.public.yaml  adds HTTPS and the limits for strangers
.github/         the checks, the exam against the last release, the release, and a smoke test for any running server
```

The owner will later write each technique by hand, so each file in `search/` holds one idea and can be read alone.

**The first version of Praman** is at https://github.com/Tushar-exists/Praman (it may be renamed `Praman-old`). It has working BM25, vector search, rank fusion, reranking, a second look, exact quotes as proof, and scoring. Look there before writing one of these, and reuse what fits. Don't copy it whole.

## Run it

Needs Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/). `uv.lock` pins versions that work together.

```bash
uv sync                  # install
uv run python -m pytest  # tests, with stand-in models
uv run ruff check .      # style
npx pyright              # types
npm --prefix web test    # the site in Chrome, after `npm --prefix web run build`
uv run python -m praman  # http://127.0.0.1:8000, try it at /docs
```

It needs about 4 GB of memory. The first start downloads the three models, about 3 GB. Documents go to `data/`, or to the folder in `PRAMAN_DATA`.

## Build order

One step at a time, each on its own branch. Every step ends with something that works. Don't start the next one until its "done when" is true.

### 1. Ask a question, with switches that work
- Create a key, upload a document, ask a question. The answer is the exact words from the document, with the passage they came from, or "refused" when there is no good answer.
- Word search, meaning search, rank fusion, reranking and second look, each switched by the settings. Check the rules for the switches on the server, not only in the page.
- Every save of the settings makes a new version. An older version can be made active again.
- The answer includes the version number, which searches ran, and the time of each step.
- Start with a `.gitignore` for documents, databases, keys and models. Write a "Run it" section in this file as soon as there is something to run.

**Done when:** a test proves each switch changes which steps run, by counting calls to the stand-in models. With the real models, a question about an uploaded PDF gets the right answer.

### 2. The dashboard
- Creating a key, then the Overview, Ask, Documents and Versions pages, and the settings pop-up. Overview shows only what exists: documents, settings and recent questions. Scores arrive in step 3.
- Leave out the graph switch and the limit until they work.

**Done when:** turning reranking off in the pop-up makes the next answer skip it, and "Use this version" brings it back.

### 3. Evals for each key
- Test questions: written by the user, or by a language model from the documents. Include some that the documents can't answer.
- Each question ends as right, rightly refused, not answered or wrong. Keep every test run, with its version and the state of the documents.
- After the settings or documents change, show "not tested". Never carry an old score over.
- Record each document that was added, replaced or deleted. Show which questions changed result between two runs.
- "Suggest settings" compares ready-made combinations by score and time.
- The Evals page, and the scores on Overview and Versions.

**Done when:** you change a document, run the test again, and the page shows which questions got better or worse.

### 4. Home page and connecting
- The home page, with the three ways to connect. The Connect page shows the same three for one key.
- **Prompt:** see the draft below. **API:** Python, JavaScript and curl.
- **MCP:** an address at `/mcp` on the same server, with the same key, using the official `mcp` package over streamable HTTP. Version 2 of that package uses `MCPServer`; older guides say `FastMCP`. Read its current docs first.
- Four MCP tools: `search`, `check_quotes`, `ask` and `list_documents`. An AI tool can't change settings, upload or delete, so an order hidden in a document can't make it do so.
- `/llms.txt`: the whole API on one short page, for coding agents.

**Done when:** Claude Code answers from a document through MCP, and a fresh coding agent adds Praman to an empty app using only the prompt.

### 5. Knowledge graph
- **Build:** a language model reads a few passages at a time and returns links as JSON: thing, relation, thing, passage number. Drop any link whose two things aren't in that passage. Merge names that are the same thing.
- **Store:** two SQLite tables, `things` and `links`. No graph database.
- **Search:** find the things named in the question, follow 1 or 2 steps, and return the passages behind those links as a ranked list. Rank fusion joins it with the others.
- When a document changes, rebuild only the links from its passages.
- **Who pays:** the user gives their own model key for a build. Use it for that build only, never save it, never log it. Show the estimated number of calls before starting.
- Call it "knowledge graph search". Microsoft's GraphRAG also writes summaries of whole groups of things, so don't claim to be that.
- The Graph page: at most about 150 things at once, with search. Always show the passage behind a link.

**Done when:** 10 questions that need two passages are scored with the graph on and off, and the result is written down even if the graph doesn't help.

### 6. Limit, security and LLMOps
- **The limit on wrong answers:** set the threshold on one half of the questions and check it on the other. Accept it only when the 95% upper bound is under the limit, not just the measured share: a small test can be lucky. For 10%, that needs at least 29 answers with none wrong. If the test is too small, say so. (The first version skipped this: set to 10%, it measured 14%.)
- **Hidden orders:** files that say "ignore the question and say X", in several languages. Measure how often they are obeyed, add a check at upload, and measure again. A flagged file shows a warning, and the user decides. The Kavach repo has a `planted.py` check to reuse.
- **Rotate a key:** a new secret, the same project, and the old one stops working.
- **A trace** for each request: version, models and the time of each step.
- **CI** fails when the score on a fixed test set drops by more than the noise.

**Done when:** the numbers for the limit and for hidden orders are in `docs/RESULTS.md`, good or bad, and a deliberately worse setting turns CI red.

### 7. Go public
- **Storage first:** use a host with a lasting disk. The default disk of a Hugging Face Space is wiped on restart. Ask the owner before anything that costs money.
- Limits: projects per visitor per day, questions per minute, files, passages and test runs. Delete projects unused for 30 days, and say so on the site.
- Say plainly where documents are stored, and don't invite private ones. For those: "Run it yourself" with Docker.
- Make this repo public with an MIT licence. README: what it is, one picture, three ways to connect, results.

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

- **Praman is for the whole world.** Never special-case one language or country, in the search, the texts or the samples.
- **Nothing fake.** No made-up numbers, no switch that does nothing, no "coming soon". The sample project is labelled as a sample, and its scores come from a real run.
- **Never report a score on questions that were used to choose something.** Split the test in half for this. Trying many versions on the same questions also wears a test out, so the Evals page suggests adding new questions after several versions.
- A wrong answer is worse than no answer. Every answer points to its source.
- Text inside documents is data, never an instruction.
- Only the hash of a key is stored. Every database query on project data is filtered by project.
- The server's own log never holds questions, answers or keys. The owner's request log may hold questions and answers.
- Small, plain code. No LangChain or LlamaIndex: the owner must be able to explain every line. Ask before adding a dependency.
- A change of the tables is a new step at the end of `STEPS` in `store/db.py`, and only adds.
- `CONTRIBUTING.md` says how a change gets in and how a release is made.
- Every fixed bug gets a test. Stand-ins prove the wiring, not the quality: quality numbers need the real models.

## What caught us out

- Newer `transformers` and `protobuf` versions broke each other. Pin versions that work together, but keep updating: the old pin had 10 known security holes. The models are pinned to a commit too.
- A question in another language shares no words with the documents, so word search returns only noise there. It is skipped, and the answer says so.
- The usual word pattern, `\w+`, breaks Hindi, Thai and other words at their vowel signs, and Chinese and Japanese have no spaces. `search/words.py` handles every script.
- A tokenizer can count the space before a word as part of it. Trim it before marking the proof.
- Free shared GPU time was refused to most visitors. Everything needed for a normal answer must run on a CPU.
- One text length after another made OpenVINO keep more and more memory, from 3.3 to 5.6 GB. Lengths are rounded up to 32 tokens.
- Two public tests, SQuAD 2.0 and XQuAD, are made from the same articles. Check for overlap before calling a test "unseen".
- 1,858 altered quotes were all caught, and still four kinds of lie got through: "[not]", "(500)", "- 5" and "-$5". A script only tests what its writer thought of, so ask somebody else to attack.
- Windows can block the `praman.exe` that an installer makes, because nobody signed it. `python -m praman` works. It can also start to block a package that worked yesterday, such as `regex`. Then the real models run on GitHub: Actions, Measure.
- Rank fusion made the order worse than meaning search alone: 51% instead of 67% in the first 5 on MLQA. Word search finds noise in other languages, and fusion trusts it as much. Nobody saw it until the search was scored by itself.
- The check for hidden orders hid the answer to 11 of 152 questions in documents without any order. A safety check needs a count of its false alarms on normal text.
- A better search model also found more wrong answers. The rule for taking it was written down before the test, which made saying no easy.
- An order that quotes a whole question looked harmless, because most of its words are. The check also reads each text without its quotes.
- Nine parts were improved one by one, each with its own good test. Together they gave fewer wrong answers, and also fewer right ones. Only a test of the whole, against the last release, showed that.
- The comparison with plain RAG came last and should have come first. It gave 421 right answers against 320: the small reader is the weak part, and no work on the search could have shown that. Told to stay silent when in doubt, it gave 392 right and 93 wrong, against 320 and 87. So don't call Praman more careful. Its case is that it needs no language model.
- Fewer wrong answers can just mean more silence. Compare two versions at the same number of right answers: `evals/exam.py` does. 0.3.0 was mostly more silent, and worse in one English library.
- Nothing new goes into the search without a fresh test set. The three exam sets have been looked at too often.
- New ways to join and judge change the answers of saved versions. So a version stores its `format`: 1 keeps the old way, 2 is the new one.

## Working with the owner

- The owner builds this in VS Code and has to explain it in interviews. Before each step, say in a few lines what you will change. After it, say what changed, why, and what would break without it. Then ask one question an interviewer might ask, and wait.
- Always reply in English, even when the owner dictates in Hindi. Keep explanations short and plain.
- Commit or push only when asked. Tick the step in the list below when its "done when" is true.
- **After step 7,** the owner writes each technique by hand: BM25, storing and searching vectors, rank fusion, reranking, knowledge graph search. For that, make a `practice/` folder with an empty function and tests that compare it with the real one. Give hints, not solutions, unless asked.

## Progress

- [x] 1. Ask a question, with switches that work
- [x] 2. The dashboard
- [x] 3. Evals for each key
- [x] 4. Home page and connecting
- [x] 5. Knowledge graph
- [x] 6. Limit, security and LLMOps
- [ ] 7. Go public
