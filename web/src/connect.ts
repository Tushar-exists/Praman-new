/** The texts that people copy to connect Praman. The prompt never holds the key itself. */

const here = () => location.origin;

export const prompt = () => `Add Praman to this project so it can answer questions from my documents.
1. Read ${here()}/llms.txt for the API.
2. Ask me to put PRAMAN_KEY in the .env file. Never write the key in code or print it. Check that .env is in .gitignore.
3. Make one server-side function, ask(question), that calls ${here()}/v1/ask. Never call it from the browser.
4. If the status is "refused", show "I couldn't find this in the documents". Don't make up an answer.
5. Show the source under every answer.
6. Test it with one question and show me the result.`;

export const LANGUAGES = {
  Python: () => `import os
import requests

reply = requests.post(
    "${here()}/v1/ask",
    headers={"Authorization": f"Bearer {os.environ['PRAMAN_KEY']}"},
    json={"question": "How many days of leave do we get?"},
    timeout=60,
).json()

if reply["status"] == "answered":
    source = reply["sources"][reply["proof"]["source"] - 1]
    print(reply["answer"], "-", source["document"])
else:
    print("I couldn't find this in the documents.")`,
  JavaScript: () => `const response = await fetch("${here()}/v1/ask", {
  method: "POST",
  headers: {
    Authorization: \`Bearer \${process.env.PRAMAN_KEY}\`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ question: "How many days of leave do we get?" }),
});
const reply = await response.json();

if (reply.status === "answered") {
  const source = reply.sources[reply.proof.source - 1];
  console.log(reply.answer, "-", source.document);
} else {
  console.log("I couldn't find this in the documents.");
}`,
  curl: () => `curl ${here()}/v1/ask \\
  -H "Authorization: Bearer $PRAMAN_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"question": "How many days of leave do we get?"}'`,
} as const;

export const claudeCode = (secret: string) =>
  `claude mcp add --transport http praman ${here()}/mcp --header "Authorization: Bearer ${secret}"`;

export const cursor = (secret: string) =>
  JSON.stringify(
    {
      mcpServers: {
        praman: { url: `${here()}/mcp`, headers: { Authorization: `Bearer ${secret}` } },
      },
    },
    null,
    2,
  );
