# How AI was used

Claude Code wrote nearly all of the code, the tests and the texts here. The commits say so: almost every one names Claude as co-author. This page says who decided what, and how the work of an AI was checked.

**The owner decided** what Praman is for, that it is free and for the whole world and not for one language, that the code stays small and modular, and when something is merged, released or published. Many smaller choices, such as dropping a feature, were argued out between two sessions of Claude, and the owner let that result stand.

**Nothing counts because an AI said so.** What is checked instead:

- **Every number comes from a script** in [evals](../evals), run with the real models. The bad ones are published too: [the results](RESULTS.md).
- **Rules are written before the test.** A bigger search model gave more right answers, and was still not taken, because it broke a rule that was fixed before the run.
- **Every change runs** the tests on stand-in models, the site in a real browser, and the real container. A change of the engine also runs the real models, and fails when the answers get worse by more than luck explains.
- **Another session attacks the work.** The quote check had caught 1,858 altered quotes in its own test. A second session of Claude, asked to break it, still got "[not]", "(500)" and "- 5" through. Those are tests now.

**What the AI got wrong,** as examples of what to look for:

- It measured its own quote check with lies that it had thought of itself, which proved less than it seemed.
- It thought that AI tools often misquote files. A test found none in 328 quotes, so the quote check is now a small feature and not the headline.
- A change of its own took the sample from 17 right answers to 13. The results page says so.
