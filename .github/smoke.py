"""Does a running Praman do its job? Waits until it is up, then makes a key, uploads a file, asks
two questions and deletes the key. Needs only Python: python3 .github/smoke.py https://my-server"""

import json
import sys
import time
import urllib.request

WAIT = 20 * 60  # seconds: the first start downloads about 3 GB of models


def call(method: str, address: str, key: str = "", body: bytes | None = None):
    headers = {"Content-Type": "application/json"} | (
        {"Authorization": f"Bearer {key}"} if key else {}
    )
    request = urllib.request.Request(address, body, headers, method=method)
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.loads(reply.read() or b"null")


def wait(server: str) -> None:
    until = time.time() + WAIT
    while True:
        try:
            print("Up:", call("GET", f"{server}/health"))
            return
        except OSError:  # nobody answers yet
            if time.time() > until:
                raise
            time.sleep(3)


def ask(server: str, key: str, question: str) -> dict:
    reply = call("POST", f"{server}/v1/ask", key, json.dumps({"question": question}).encode())
    print(f"{question} -> {reply['status']}: {reply['answer']}")
    return reply


def main() -> None:
    server = sys.argv[1].rstrip("/")
    wait(server)
    key = call("POST", f"{server}/v1/keys", body=b'{"name": "Smoke test"}')["key"]
    try:
        text = b"Tokyo Tower was finished in 1958. It is 333 metres high."
        call("POST", f"{server}/v1/documents?name=tower.md", key, text)
        reply = ask(server, key, "When was the Tokyo Tower finished?")
        assert reply["answer"] == "1958" and reply["proof"], "wrong answer, or no proof"
        reply = ask(server, key, "Who won the chess championship?")
        assert reply["status"] == "refused", "answered what the document doesn't say"
    finally:
        call("DELETE", f"{server}/v1/key", key)
    print("It works.")


if __name__ == "__main__":
    main()
