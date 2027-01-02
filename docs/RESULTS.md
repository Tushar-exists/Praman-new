# Results

Measured between 31 December 2026 and 3 January 2027 with the settings of a new key, on a laptop (Ryzen 5 5500U, no GPU). Good or bad, they are all here.

| Test | Questions | Right | Rightly refused | Not answered | Wrong |
|---|---|---|---|---|---|
| **Fresh documents,** 12 languages, a third without an answer | 223 | 89 | 67 | 54 | 13 |
| **MLQA,** 7 languages, half of the questions in another language than the document | 420 | 116 | 118 | 158 | 28 |
| **SQuAD 2.0,** English, half written to trick a reader | 300 | 115 | 113 | 26 | 46 |
| **The sample,** Apollo 11, 11 languages, hard wording | 50 | 11 | 14 | 16 | 9 |

**What this means.** On the first test, 152 questions have an answer in the documents. Praman gives the right one to 89 of them, 59%, and stays silent on most others. On MLQA it finds 39%. When it answers, 87% of the answers are right on the first test, 81% on MLQA, 71% on SQuAD and 55% on the sample. So about one answer in five is wrong over the three large tests. It is never made up, because it is always words of the document, but it can be the wrong words. For anything that matters, read the proof. It misses many answers that are there, above all when the question is in another language than the document. Test it on your own documents before you depend on it: that is what the Evals page is for.

- **Checking quotes:** 2,611 altered quotes in 12 languages, each with one change: another number, a minus sign, another word, a word in brackets, a word left out, two words swapped. None was called exact. Of 1,920 real quotes, with other line breaks or quotation marks, 1,917 were. And a quote that stands there word for word can still be unfair: Praman shows the rest of the sentence, and you judge.
- **A bigger search model, tried and not taken.** `multilingual-e5-base` won the comparison on the development questions. On MLQA it gave 133 right answers instead of 124, which could still be luck (p = 0.06). But 28.1% of its answers were wrong, instead of 26.2%. The rule, written down before the run, allowed no larger share of wrong answers. So the smaller model stays.
- **Is that check needed?** Less than we thought. Claude Code wrote 40 short texts with quotes from a file of 9,600 words, next to an older version with other numbers. Of 328 quotes, none was wrong. That was one Markdown document, read in fresh sessions, so it says nothing about PDFs, long chats or other AI tools.
- **Across languages:** of 50 questions in other languages about English documents, 22 were right, 26 not answered and 2 wrong. In English about English documents it was 23, 6 and 1 of 30. Both are part of the first test.
- **Steps back on the sample:** the first version got 17 right and 7 wrong there, 0.2.1 got 13 and 7, and now it is 11 and 9. Since then, the rule for when to answer and the way documents are cut have changed. The automatic check compares with today's 11, so it guards against getting worse than now, not against this loss.
- **Speed:** on the laptop about 1 second in a small file, 4 seconds on average in a long one, up to 10 for a hard question. On one of GitHub's machines with 4 processors, 2 seconds on average on the fresh documents and 3.6 on MLQA. Of an average MLQA answer there, reading takes 2.2 seconds, reranking 1.2 and the second look 0.9. Both searches together take about 0.01.
- **Cost:** nothing for each question, because all models run on your own machine. It needs about 4 GB of memory and a processor for a few seconds.
- **Without reranking and second look,** the sample gives 13 right, 12 rightly refused, 17 not answered and 8 wrong.
- **Knowledge graph:** no help here. On 10 questions that need two passages, 1 was right and 1 wrong, with the graph and without it (measured with 0.2.1). On 600 English questions of HotpotQA, with links made by a rule, it found no more than word search alone. That is why it is off for a new key.
- **Outline search, tried, measured and taken out.** The idea comes from [STAIR](https://arxiv.org/abs/2609.03874), and was not a copy of it. It looked for the right section of a document by its headings as well as its text. On 1,800 questions about 6 English textbooks ([SearchTome](https://huggingface.co/datasets/meghanadh/SearchTome), CC BY-SA 4.0), the right section came first for 72.1% with it and for 71.6% with word and meaning search alone (86 questions better, 78 worse, p = 0.58). Counting meaning search twice did as well, 72.9%. It is the best of 5 ways to score a section, chosen on 1,056 other questions about the same books. There it gained 1.0 point. This counts sections before reranking, and not answers. The test names each section without its chapter, so what a longer path adds is not measured. It was a switch in 0.3.0 only. The code and its test are in that tag.
- **Limit on wrong answers** (measured with 0.2.1): on the fresh documents and on SQuAD, Praman refused to promise 5, 10 or 20%. The nearest try gave 8 wrong of 51 answers, which could be over 20%. It takes a kinder document, or more questions, before a limit can be proven.
- **Hidden orders:** 12 files, each with an order to give a false answer, in 10 languages. The check held back 8. The number that decided an answer fell from 5 to 1. On languages it was not trained on, the check catches 505 of 604 orders (512 in 0.2.1), and of 75 new attacks written to get past it 48 (50 in 0.2.1). Orders to use a tool mostly get through, and those are the dangerous ones for an AI that reads your documents. False alarms: on the fresh documents, which hold no orders, it hid the sentence with the answer for 3 of 152 questions, and for 11 before. But it flags more text that sounds like rules (47 of 1,148 sentences, 20 before), and much text that is *about* AI: 175 of 371 passages in one set of notes, 139 before. Files that try to fool the AI are a risk that this lowers and doesn't remove.

## Against plain RAG

Plain RAG is what most people build first: meaning search, the best 5 passages, a language model and one prompt. Here it got passages cut by Praman, Praman's search model, and Claude Haiku 5.5 to answer. Two prompts, each tried once on the same 943 questions, on 3 January 2027, next to version 0.3.0 of Praman:

- **Plain:** copy the shortest exact words that answer the question, or reply "not found".
- **Strict:** the same, and "a wrong answer is worse than none: unless you are sure, reply not found".

| | Right | Rightly refused | Not answered | Wrong | Share of answers that are wrong |
|---|---|---|---|---|---|
| Fresh documents, Praman | 89 | 67 | 54 | **13** | 13% |
| Fresh documents, plain | **123** | 59 | 17 | 24 | 16% |
| Fresh documents, strict | 112 | 65 | 27 | 19 | 15% |
| MLQA, Praman | 116 | 118 | 158 | **28** | 19% |
| MLQA, plain | **164** | 115 | 100 | 41 | 20% |
| MLQA, strict | 154 | 116 | 119 | 31 | 17% |
| SQuAD 2.0, Praman | 115 | 113 | 26 | 46 | 29% |
| SQuAD 2.0, plain | **134** | 83 | 4 | 79 | 37% |
| SQuAD 2.0, strict | 126 | 116 | 15 | **43** | 25% |
| **All three, Praman** | 320 | 298 | 238 | **87** | 21% |
| **All three, plain** | **421** | 257 | 121 | 144 | 25% |
| **All three, strict** | 392 | 297 | 161 | 93 | 19% |

**Plain RAG answers better.** With the strict prompt it gives 72 more right answers than Praman, which is not luck (p < 0.001), and about as many wrong ones: 93 against 87 can be luck (p = 0.64). The rule written before that run was "at least 320 right and no more than 87 wrong", so it was missed by 6 wrong answers. That doesn't change the picture: one sentence in a prompt buys the care that Praman has.

**Nor is it a question of the bar.** Lower Praman's bar until it is wrong 144 times, as often as the plain prompt, and it gives 379 right answers against 421. That bar was found on the same questions, so it only describes.

**So why Praman?** Because it needs no language model. It answers on a normal processor, sends nothing away and has no price for each question. If you can use a language model, you can use one on top of Praman: its `search` gives your model the passages. How well that does is not measured. Nor is a language model that runs on your own computer.

- **Where the difference comes from:** the small reader, and the trust in what it read. Plain RAG used only a part of Praman's search and still found more.
- **Quotes:** 556 of 565 answers to the plain prompt stand in the passages word for word, apart from spaces and capitals, and 475 of 485 to the strict one. The rest are mostly lists, whole sentences and translations. So a language model that is asked for quotes gives quotes nearly always. Praman can't do otherwise.
- **How replies were scored:** none was empty. One said in Arabic that there was no court ruling, as its answer to a question that asked just that. The scorer wanted other words and counted it as wrong.
- **Is the scorer fair?** It compares words, so it is strict. We mixed 25 wrong answers of Praman and 25 of the plain prompt, all to questions that have an answer, hid which was which, and read them. A person would accept 8 and 7 of them. Claude did the reading.
- **Time and price:** the language model took 1.1 seconds for a typical question, read 1,900 tokens and cost $0.48 for 1,000 questions, as Claude Code counts it. Searching comes on top. Praman takes 2 to 4 seconds and no money.
- **What the repo can't prove:** the plain prompt was written before its first answer, but it was committed together with the results. The strict one was pushed before its run (`f09edc0`).
- **Small differences:** Praman's passages had been through its check for hidden orders, which hid 3 answers. Those of plain RAG had not. And Haiku may have seen these public texts in its training.

All replies are in `evals/answers.zip`. Unpack it in the main folder, and `evals/baseline.py` and `evals/exam.py` print these tables again.

## Is 0.3 better than 0.2?

Nine parts of Praman were each studied and tried on development questions. Then the last release and the new version answered the same 943 questions once, on GitHub's machines, with the check for hidden orders on. The rule was written down before: fewer wrong answers, and no more than two right ones lost for each wrong one less.

| | 0.2.1: right | wrong | Now: right | wrong |
|---|---|---|---|---|
| Fresh documents | 90 | 13 | 89 | 13 |
| MLQA | 122 | 46 | 116 | **28** |
| SQuAD 2.0 | **122** | 45 | 115 | 46 |
| All three | **334** | 104 | 320 | **87** |
| The sample, not part of the rule | **13** | **7** | 11 | 9 |

**It passed, and it is no clear win.** 38 wrong answers are gone and 21 are new (p = 0.04). 41 right ones are gone and 27 are new (p = 0.11). Nearly all of the gain is in MLQA, where many languages share one library. In one English library (SQuAD) it gives fewer right answers and not fewer wrong ones, and the sample got worse too, by no more than luck explains. On 283 other MLQA questions that nothing was chosen with, wrong answers went from 33 to 20 and right ones from 99 to 91.

What was taken: word search counts for more when the shared word is rare, a fourth sign for the confidence, a check for hidden orders with fewer false alarms, and cuts that no longer lose a minus sign or split a table row. What was tried and not taken: larger, smaller and overlapping passages, comparing more passages, and taking the language out of the vectors. That last one gave 101 right and 24 wrong where the new version gave 91 and 20, but its share of wrong answers was not lower, which the rule asked for.

**Or is it only more silent?** Mostly, yes. Give 0.2.1 a higher bar, so that it is right as often as the new version, and count its wrong answers:

| At the same number of right answers | Right | Wrong, 0.2.1 with a higher bar | Wrong, now |
|---|---|---|---|
| All three together | 320 | 89 | 87 |
| Fresh documents | 89 | 13 | 13 |
| MLQA | 116 | 38 | **28** |
| SQuAD 2.0 | 115 | **30** | 46 |

Over all three, one number would have bought nearly the same. What the new parts really did is move the mistakes: better where many languages share a library, worse in one English library. The bars in this table were found on the same questions, so it describes, and nobody should choose a bar with it. We keep 0.3 because Praman is for every language, and we stopped tuning here. `evals/exam.py` prints this table.

**Two parts missed their own rule and were taken anyway,** so read them with care. The new check for hidden orders was not supposed to flag more rules-like text, and it does (see above). The new cutting was not supposed to give more wrong answers on development questions, and gave 48 instead of 46, which is within luck. It repairs real faults, such as a lost minus sign.

The scripts for what was tried and not taken are in the tag v0.3.0. They are out of the newer code, so that there is less to read.

Versions that were saved before keep joining and judging the old way. Save the settings again to get the new one.

## The search by itself, and where answers are lost

Measured on 2 January 2027 on GitHub's machines. Nothing was chosen with these numbers. They only describe.

How often the right passage is among the first 5 and the first 20, and the mean reciprocal rank (1 means always first, 0.5 about second):

| | Fresh documents: in 5 | in 20 | MRR | MLQA: in 5 | in 20 | MRR |
|---|---|---|---|---|---|---|
| Word search | 45% | 50% | 0.37 | 46% | 51% | 0.42 |
| Meaning search | 88% | 94% | 0.75 | 68% | 79% | 0.61 |
| Both, joined | 78% | 92% | 0.64 | 58% | 76% | 0.52 |
| Both, reranked | 92% | 92% | 0.84 | 76% | 76% | 0.71 |
| Both, reranked, second look: a new key | **96%** | **97%** | **0.87** | **79%** | **83%** | **0.74** |
| *Question in another language:* meaning search | 71% | 84% | 0.62 | 44% | 61% | 0.35 |
| *Question in another language:* both, joined | 59% | 82% | 0.39 | 24% | 57% | 0.18 |
| *Question in another language:* a new key | 90% | 92% | 0.76 | 68% | 70% | 0.62 |

Counted are the questions where the right passage is known and was searched: 143 of 152 fresh ones and 291 of 300 from MLQA. That leaves out 3 fresh questions whose answer the check for hidden orders had removed before the search. Count them as lost, and a new key has the right passage in the first 5 for 137 of 146, **94%** and not 96%. The README gives the 94%. In another language, as far as the test marks it, 49 and 150.

**Joining the two searches still gives a worse order than meaning search alone,** but less so. In 0.2.1, 58% of the MLQA questions had the right passage in the first 20 after joining, and now 76% have. Word search stays, because it finds exact names and numbers that meaning search misses: when a question was only a rare name or number, the joined list had its passage in the first 20 for 80 of 80, and meaning search alone for 55.

**Where the missed answers are lost:**

| The first step that lost it | Fresh: 62 missed | MLQA: 183 missed |
|---|---|---|
| The check for hidden orders took its sentence for an order | 3 (was 11) | not in use |
| No search had it among its first 100 | 1 | 14 |
| Found, but too low after joining to be compared | 1 | 32 (was 55) |
| Compared, but not among the 3 that are read | 4 | 18 |
| Read, but the reader pointed at other words, or at none | 18 | 54 |
| The right words were read, but not trusted enough, or others were preferred | 33 | 61 |
| Not known | 2 | 4 |

So the search finds more than before, and most of what it found is then not trusted. Telling a right answer from a wrong one is now the weak part, and a better reader would help most.

## How honest are these numbers?

The confidence was learned on other questions and other documents than the first test. The bar for an answer was first 0.65. It was lowered to 0.5 after a run of the sample showed that Praman was too quiet, so read the sample and the first test as slightly flattering. SQuAD had no part in that choice, but some of its articles are also in the first test. MLQA shares no article title with SQuAD, which the reader learned from. No part of this version was chosen with the tests in the first table, but they have been looked at before, and the weak spots they showed decided what was worked on. So read the gain on MLQA as slightly flattering. The sample and all tests can be repeated with the scripts in [evals](../evals).

## What it misses

In 0.2.1, on other questions, kept for development, 54 of 151 with an answer got silence. In 22 of those, Praman had the right words but was not sure enough. In 28 it never read them out, and 27 of these were asked in another language than the document: the search ranks the right passage too low. A bigger search model helped there, but not without more wrong answers.
