# Design

## The idea
Most RAG code is the same everywhere: split, embed, search, rerank, prompt. The part that differs is whether it works on *your* documents, and that is the part people skip. Praman does the common part for you and measures the rest.

## Path of a question
1. **Search** by words (BM25) and by meaning (multilingual vectors). Reciprocal rank fusion joins the two lists.
2. **Rerank** the top 20 with a model that reads the question and passage together.
3. **Second look.** If even the best passage scores badly, 100 are compared instead of 20.
4. **Read.** A reading model marks the exact words that answer the question. Its confidence is how much likelier those words are than "no answer here".
5. **Answer or refuse,** depending on the threshold for that project.
6. **Write,** if asked to: a language model answers from the same passages. If it cites nothing, or cites a passage it wasn't given, the reply becomes a refusal.

## How a project is scored
- Test questions come from a language model that sees one passage at a time, or from you. A question is kept only if its answer is in the passage word for word and isn't given away by the question.
- Eight questions that no company document answers are added. The right reply to them is a refusal.
- Every method answers every question. One half of the questions picks the method and threshold. The score is measured on the other half.
- An answer is right if it shares at least half of its words with the expected one, as in the public benchmark, and every number matches.
- Each question ends in one of four ways: right, rightly refused, not answered, or wrong.
- Right is +1, no answer is 0, wrong is −1. So the threshold settles where silence beats guessing.
- **The dial** sets a limit instead: at most 5%, 10% or 20% of answers wrong. It is set on one half and checked on the other.
- **A small test can't prove much, and the dashboard says so.** 0 wrong out of 8 answers still allows a true rate of 31%. The upper limit shown is the exact binomial one, at 95%. To rely on 10%, a test needs at least 29 answers with none wrong.
- If two methods tie, the simpler and faster one wins.

## Trade-offs

| Choice | What it gives | What it costs |
|---|---|---|
| **Quotes by default, written answers on request** | An exact quote can't be invented, and needs no GPU | It reads less naturally, and can't join facts from two places |
| **Questions written from single passages** | A test in a minute, for any document | They are easier than real questions, because they borrow the passage's words. Real use will score lower |
| **SQLite and files** | One process, nothing to set up | One server. Postgres and object storage come later |
| **An index is replaced whole** | A crash never leaves half an index | Each upload rewrites the project's index. Fine at 600 passages, not at 600,000 |
| **Exact vector search** | Always finds the nearest passage, about 1 ms for 20,000 | Needs an approximate index beyond a few million |
| **Keys in the browser** | No accounts to build yet | Anyone with the key has the project |

## Which model reads
Search was good and answers were not, so I compared three models on the same questions and passages. None of them chose or tuned anything on these questions.

| Given what search found | English right | Hindi right | Refused when it should | Time |
|---|---|---|---|---|
| XLM-R base (the old one) | 50% | 15% | 91% | 0.8 s |
| Qwen3-4B, told to quote or refuse | 37% | 18% | 79% | 25.6 s |
| **XLM-R large** | **66%** | **41%** | 88% | 3.3 s |

I expected the language model to win. It had to copy the exact words, ran in 4-bit form, and one prompt was tried, so this says little about language models in general. It does say which one to use here. 200 answerable, 200 unanswerable and 80 Hindi questions, on a 4-core machine. Repeat it with the `Readers` workflow.

## What broke
**The dial made a promise it couldn't keep.** With the old reader, "at most 10% wrong" gave 22% wrong on unseen questions. The model was often sure and wrong, so no threshold could separate the two. The better reader brought it down to 14% (23 of 170 answers, so the true rate could be 19%). That still breaks the promise, so the dashboard calls it a limit you ask for, and shows what was measured beside it. The likely cause is that the tuning articles and the test articles differ, as any two sets of documents do.

**It answered with confidence and was wrong.** "When was the first iPhone released?" returned the date of an iPod. The passages held no answer, and the threshold was a guess. That is why every project now gets its own threshold from its own test, and why the test includes questions with no answer.

**Free GPU time was not for visitors.** Written answers worked in theory, and the first live test was refused: people coming from another website get almost no GPU time. The server now writes on its CPU when that happens, in about 8 seconds.

**The benchmark needed ten hours.** It ran one question every 15 seconds and hit the time limit a quarter of the way through. It is now split between 16 machines.

**The first deployment failed twice.** The newest Gradio and the pinned `transformers` need different versions of the same library, and the server came with a `protobuf` too old for the tokenizer. Both limits are now written down in the package.
