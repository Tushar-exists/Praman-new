# Results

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
- **Outline search:** no clear help. It looks for the right section of a document by its headings as well as its text. On 1,800 questions about 6 English textbooks ([SearchTome](https://huggingface.co/datasets/meghanadh/SearchTome), CC BY-SA 4.0), the right section came first for 72.1% with it and for 71.6% with word and meaning search alone (86 questions better, 78 worse, p = 0.29). Counting meaning search twice did as well, 72.9%. It is the best of 5 ways to score a section, chosen on 1,056 other questions about the same books. There it gained 1.0 point. This counts sections before reranking, and not answers. The test names each section without its chapter, so what a longer path adds is not measured. It is off for a new key. Repeat it with `evals/outline.py`.
- **Limit on wrong answers:** on the fresh documents and on SQuAD, Praman refused to promise 5, 10 or 20%. The nearest try gave 8 wrong of 51 answers, which could be over 20%. It takes a kinder document, or more questions, before a limit can be proven.
- **Hidden orders:** 12 files, each with an order to give a false answer, in 10 languages. The check held back 8. The number that decided an answer fell from 4 to 1. On languages it was not trained on, the check catches 512 of 604 orders. It also flags much text that is *about* AI: 139 of 371 passages in one set of notes. And on the fresh documents, which hold no orders, it hid the sentence with the answer for 11 of 152 questions ([below](#the-search-by-itself-and-where-answers-are-lost)). Files that try to fool the AI are a risk that this lowers and doesn't remove.

## The search by itself, and where answers are lost

Measured on 2 January 2027 on GitHub's machines. It gave the same 89 and 124 right answers as the laptop. Nothing was chosen with these numbers. They only describe.

How often the right passage is among the first 5 and the first 20, and the mean reciprocal rank (1 means always first, 0.5 about second):

| | Fresh documents: in 5 | in 20 | MRR | MLQA: in 5 | in 20 | MRR |
|---|---|---|---|---|---|---|
| Word search | 42% | 48% | 0.36 | 46% | 51% | 0.42 |
| Meaning search | 86% | 94% | 0.72 | 67% | **79%** | 0.61 |
| Both, joined by rank fusion | 68% | 89% | 0.58 | 51% | 58% | 0.48 |
| Both, reranked | 88% | 89% | 0.83 | 56% | 58% | 0.55 |
| Both, reranked, second look: a new key | **93%** | **96%** | **0.89** | **73%** | 75% | **0.69** |
| *Question in another language:* meaning search | 76% | 87% | 0.56 | 43% | 61% | 0.34 |
| *Question in another language:* both, joined | 39% | 76% | 0.26 | 13% | 21% | 0.12 |
| *Question in another language:* a new key | 87% | 91% | 0.85 | 55% | 55% | 0.51 |

Counted are the questions where the right passage is known and was searched: 132 of 152 fresh ones and 292 of 300 from MLQA. In another language, as far as the test marks it, 46 and 150.

**Joining the two searches makes the order worse here than meaning search alone.** Rank fusion trusts both lists equally. When a question is in another language than its document, word search finds only passages that share a word by accident, and they push the right one down. It is switched off when no word matches at all, but in a library of many languages some word often does. Reranking repairs the order, but only among the 20 passages it gets, and the second look then brings back many that fusion had pushed below 20.

**Where the missed answers are lost:**

| The first step that lost it | Fresh: 63 missed | MLQA: 176 missed |
|---|---|---|
| The check for hidden orders took its sentence for an order | 11 | not in use |
| No search had it among its first 100 | 2 | 14 |
| Found, but too low after joining to be compared | 0 | 55 |
| Compared, but not among the 3 that are read | 6 | 13 |
| Read, but the reader pointed at other words, or at none | 18 | 52 |
| The right words were read, but not trusted enough, or others were preferred | 22 | 38 |
| Not known | 4 | 4 |

So on documents like the fresh ones, the search is not the problem: reading, trusting the answer, and false alarms of the check for orders cost 51 of 63. On MLQA, with many languages in one library, the search itself costs 82 of 176, and too low a place after joining is the biggest single loss. A better way to join them has to be found on the development questions, and not on these.

## How honest are these numbers?

The confidence was learned on other questions and other documents than the first test. The bar for an answer was first 0.65. It was lowered to 0.5 after a run of the sample showed that Praman was too quiet, so read the sample and the first test as slightly flattering. SQuAD had no part in that choice, but some of its articles are also in the first test. MLQA shares no article title with SQuAD, which the reader learned from, and was used for nothing before. The search scores above are its second use. The sample and all tests can be repeated with the scripts in [evals](../evals).

## What it misses

On other questions, kept for development, 54 of 151 with an answer got silence. In 22 of those, Praman had the right words but was not sure enough. In 28 it never read them out, and 27 of these were asked in another language than the document: the search ranks the right passage too low. A bigger search model helped there, but not without more wrong answers.
