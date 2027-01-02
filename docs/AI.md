# How AI was used

Claude Code wrote nearly all of the code, the tests and the texts here. The commits say so: almost every one names Claude as co-author. This page says who decided what, and how the work of an AI was checked.

**The owner decided** what Praman is for, that it is free and for the whole world and not for one language, that the code stays small and modular, and when something is merged, released or published. Many smaller choices, such as dropping a feature, were argued out between two sessions of Claude, and the owner let that result stand.

**Nothing counts because an AI said so.** What is checked instead:

- **Every number comes from a script** in [evals](../evals), run with the real models. The bad ones are published too: [the results](RESULTS.md).
- **Rules are written before the test.** A bigger search model gave more right answers, and was still not taken, because it broke a rule that was fixed before the run.
- **Every change runs** the tests on stand-in models, the site in a real browser, and the real container. A change of the engine also runs the real models, and fails when the answers get worse by more than luck explains.
- **Another session attacks the work.** The quote check had caught 1,858 altered quotes in its own test. A second session of Claude, asked to break it, still got "[not]", "(500)" and "- 5" through. Those are tests now.

**Rules also gave way.** Two parts of 0.3.0 missed the rule that was written for them: the new check for hidden orders flags more text that sounds like rules, and the new cutting gave 48 wrong answers instead of 46 on the development questions. They were taken anyway, by Claude, because each repairs a real fault, and the owner was told before the release. That is a judgement and not a pass, and [the results](RESULTS.md) say so.

**What the AI got wrong,** as examples of what to look for:

- It measured its own quote check with lies that it had thought of itself, which proved less than it seemed.
- It thought that AI tools often misquote files. A test found none in 328 quotes, so the quote check is now a small feature and not the headline.
- Its changes took the sample from 17 right answers to 13, and then to 11. Each was small enough to pass the check, and the recording that the check compares with was replaced each time.
- It released 0.3.0 as fewer wrong answers. A reviewer, another session of Claude, asked if it was only more silent. Mostly it was.
- It worked on the search for days before it compared Praman with plain RAG. That showed in 15 minutes that the small reader is the weak part: [421 right answers against 320](RESULTS.md#against-plain-rag).
- It then called Praman "the more careful one". The reviewer didn't accept that, and one more sentence in the prompt of plain RAG showed why: nearly as few wrong answers, and still 72 more right ones.
- It built a new search by headings in one evening. It made no measurable difference, and was taken out again.
