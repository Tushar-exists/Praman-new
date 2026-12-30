export const snippets = (server: string, key: string) => ({
  curl: `# add a document
curl "${server}/v1/documents?name=policy.pdf" \\
  -H "Authorization: Bearer ${key}" \\
  --data-binary @policy.pdf

# ask it something
curl ${server}/v1/ask \\
  -H "Authorization: Bearer ${key}" \\
  -H "Content-Type: application/json" \\
  -d '{"question": "How many days of leave do we get?"}'`,
  Python: `import requests

API = "${server}/v1"
KEY = {"Authorization": "Bearer ${key}"}

with open("policy.pdf", "rb") as file:
    requests.post(f"{API}/documents?name=policy.pdf", headers=KEY, data=file)

reply = requests.post(f"{API}/ask", headers=KEY, json={
    "question": "How many days of leave do we get?",
}).json()

print(reply["answer"] or "Not in these documents")`,
  JavaScript: `const reply = await fetch("${server}/v1/ask", {
  method: "POST",
  headers: {
    Authorization: "Bearer ${key}",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ question: "How many days of leave do we get?" }),
}).then((r) => r.json());

console.log(reply.answer ?? "Not in these documents");`,
});
