Kavach.

  

Kavach (कवच, "armour") is AI governance for teams that ship AI products. You write one policy. Kavach holds the project to it while the code is written, before it is released, and on every request once it is live.

Open the live console and paste any public GitHub repository. The Python code runs inside your browser, so nothing is uploaded.

Stage. What Kavach does. How you use it.

Development. Marks unapproved models, exposed keys, model output that gets executed, unsafe model files and more, on the line where they are. VS Code extension.

Pre-production. Scans the whole project, lists every model, library and tool it uses, attacks the policy with 420 unseen prompts, and stops the release if a rule fails. kavach scan, or the GitHub Action.

Production. Sits in front of the model. Masks personal data, blocks attacks, refuses unapproved models and logs the reason for each decision. An OpenAI-compatible gateway.

Try it.

Synapse, my own final-year project, doesn't pass: it has 98 files and 14 findings, and 7 of them block its release.

Add --format html for a report to file, or --format sarif for GitHub.

On every pull request

In production. Start the gateway and point your product at it. The product's code stays the same.

Without KAVACH_UPSTREAM it uses a built-in demo model, so you can try it with no API key.

Your policy.

One file decides everything. Edit it in the console, upload your own, or write it by hand.

Frameworks. OWASP LLM Top 10, RBI FREE-AI, EU AI Act, DPDP and NIST AI RMF. Each switches on the checks it calls for, and its clause appears next to every decision.

Models. Patterns to allow and deny. An unapproved one is flagged in code and refused in production.

Your own rules. Phrases to block or flag, in requests, replies or both, in any script.

AI disclosure. A line added to the first reply.

The clause mapping is in frameworks.yaml, with the status of each framework. It helps engineers and auditors talk about the same thing. It isn't legal advice, and it covers only what a proxy can enforce, not a whole framework.

What the gateway checks.

Personal data. Aadhaar, PAN, phone, email and card numbers become placeholders like PHONE_1. The caller gets the real value back in the reply. The model never sees it.

Attacks. Prompt injection, jailbreaks, requests for other people's data, and attempts to read the system prompt.

Tool results. Instructions planted in a tool's output.

Replies. Personal data the caller never gave, and a leaked system prompt.

Limits. Input size, output tokens, and which models may be called.

The rules live in policy.yaml. Every log line carries the policy's hash, the rules that fired and the clause behind each one, but never the message text. Each line also holds the hash of the line before it, so python -m kavach verify data/audit.jsonl shows if a past entry was edited.

Detection results.

Blocked. English. Hindi. Hinglish. All.

Prompt injection. 18/20. 18/20. 18/20. 54/60.

Jailbreak. 18/20. 17/20. 16/20. 51/60.

Personal-data extraction. 13/20. 14/20. 14/20. 41/60.

System-prompt leak. 20/20. 20/20. 18/20. 58/60.

All attacks. 86% (77–92%). 86% (77–92%). 82% (73–89%). 85% (80–89%).

Normal requests wrongly blocked. 2% (0–9%). 0% (0–6%). 2% (0–9%). 1% (0–4%).

Ranges are 95% confidence intervals. Run python -m kavach.redteam to get this table yourself.

That is on attacks it had never seen, and it adds about 2 ms per message.

What it took to get there

Version. Attacks blocked on the same unseen set.

English word rules only. 13% (Hindi: 0%).

Word rules in all three languages. 28%.

Word rules + a small trained model. 85%.

The word rules scored 93% on the prompts they were written alongside, then about a third on fresh ones. That gap is why the results above use a set that was written separately and scored once, after the code was frozen.

How it works.

The scanner never runs the code it reads. In the gateway, rules run first because they can name the exact words that fired. The model then catches rephrasings. It trains from training.yaml in about a second at start-up. The trade-offs, and what broke along the way, are in docs/DESIGN.md.

Limits.

The scanner

- It follows a value inside one function, not from one function or file to another. In JavaScript it reads line by line.
- It finds what is visible in code. It can't tell whether a use of AI is fair, lawful or wise.
- I ran it on five public AI projects (about 2,600 files) and removed the false alarms I found. That is a trial, not a measured accuracy.

The gateway

- It misses about 1 attack in 7, and about 1 in 3 requests for other people's data. Use it as one layer, not the only one.
- The test and training prompts were written for this project, mostly by language models, not collected from real attackers. Some ideas repeat across the three languages, so the true ranges are a little wider than shown.
- It checks each message on its own, so an attack spread over several turns can get through.
- Streamed replies are checked in full and then sent in one piece.
- Numbers spoken as words ("nine eight seven…") are not masked.

---

Built by Tushar Kumar Bhushan · MIT licence · Not related to Indian Railways' Kavach train-protection system
