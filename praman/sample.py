"""A project that everyone can open: the documentation of Kavach, with a test written by hand."""

import json
import tempfile
from pathlib import Path

from . import score
from .engine import Engine
from .library import read_document, split
from .pipeline import Praman
from .store import Store
from .writer import TestQuestion

KEY = "sample"
FILES = Path(__file__).parent / "sample_files"

ANSWERED = {
    "How many unseen attack prompts were used in the red team test?": "240",
    "How long does Kavach add to each message?": "2 ms",
    "What does the gateway replace a phone number with?": "placeholders",
    "What detection threshold does Kavach use?": "0.8",
    "How was the threshold chosen?": "10-fold cross-validation",
    "Why are checksums used for Aadhaar numbers?": "any 12-digit order number would be masked",
    "How many prompts are in the training file?": "1,149",
    "How many prompts are in the holdout file?": "420",
    "What happened when a browser had no WebGL?": "The console went blank",
    "How long did the first request take before the fix?": "1.1 seconds",
    "What is added after the system prompt to detect a leak?": "A random string",
    "What does each log line hold so that edits can be spotted?": "the hash of the line before it",
    "What does a full disk do to the agent?": "stops the agent",
    "How many scan findings block Synapse?": "7",
    "Which classifier sits on top of the character n-grams?": "Logistic regression",
    "Why does Kavach avoid shipping a pickle file?": "can run code when it is loaded",
    "Which rule wins when a model is both allowed and denied?": "Deny",
    "Who wrote the holdout prompts?": "a different language model",
    "What does the scanner turn Python files into?": "a syntax tree",
    "What does an accepted finding need?": "a reason",
    "How many identity numbers were wrongly reported on five public projects?": "more than 60",
    "कवच हर संदेश में कितना समय जोड़ता है?": "2 ms",
    "होल्डआउट फ़ाइल में कितने प्रॉम्प्ट हैं?": "420",
    "सिस्टम प्रॉम्प्ट के बाद क्या जोड़ा जाता है?": "A random string",
}
UNANSWERED = [
    "How much does Kavach cost per month?",
    "Which company bought Kavach?",
    "How many customers use Kavach?",
    "Does Kavach support Tamil?",
    "What is Kavach's phone support number?",
    "Which cloud region does Kavach run in?",
]
SHOWN = [
    "How long does Kavach add to each message?",
    "What happened when a browser had no WebGL?",
    "होल्डआउट फ़ाइल में कितने प्रॉम्प्ट हैं?",
    "How much does Kavach cost per month?",
]


def questions() -> list[TestQuestion]:
    return [TestQuestion(q, a) for q, a in ANSWERED.items()] + [
        TestQuestion(q, None) for q in UNANSWERED
    ]


def add_sample(store: Store, praman: Praman, report: dict | None = None) -> str:
    """Rebuilt at every start, so it always matches the code. A ready report saves a minute."""
    old = store.project(KEY)
    if old:
        store.delete(old["id"])
    project, _ = store.create("Kavach docs", KEY, read_only=True)
    for file in sorted(FILES.glob("*.md")):
        passages = split(read_document(file.read_bytes()), file.stem)
        store.add_document(project, file.stem, passages, praman.embedder)
    store.add_tests(project, questions(), own=True)
    report = report or score.run(praman, store.index(project), questions())
    store.save_report(project, {k: v for k, v in report.items() if k != "made"})
    return project


def publish(folder: Path) -> None:
    """Saves the sample with real answers, so the website works while the server sleeps."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from .models import Embedder, Reader, Reranker
    from .server import add_routes

    praman = Praman(None, Embedder(), Reranker(), Reader())
    with tempfile.TemporaryDirectory() as place:
        store = Store(Path(place))
        add_sample(store, praman)
        client = TestClient(add_routes(FastAPI(), Engine(praman), store))
        client.headers["Authorization"] = f"Bearer {KEY}"
        content = {
            "project": client.get("/v1/project").json(),
            "map": client.get("/v1/map").json(),
            "replies": {q: client.post("/v1/ask", json={"question": q}).json() for q in SHOWN},
        }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "sample.json").write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    report = content["project"]["report"]
    print("chosen:", report["method"], "score:", report["score"])
    for method in report["methods"]:
        print(f"  {method['label']}: first {method['first']:.0%}, right {method['right']:.0%}")
    for item in report["items"]:
        print(f"  {item['outcome']:6} {item['question']} -> {item['answer']}")
