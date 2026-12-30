import { useState } from "react";
import { claudeCode, cursor, LANGUAGES, prompt } from "../connect";
import { Code, Tabs } from "./basics";

const WAYS = ["Prompt", "API", "MCP"] as const;
const ABOUT = {
  Prompt: "Paste this into your coding agent. It reads the API, adds one function and tests it.",
  API: "One call from your own server. Put your key in the environment as PRAMAN_KEY.",
  MCP: "Claude Code, Cursor and other AI tools can ask your documents directly. They can't change anything.",
};

export function Connect({ secret }: { secret?: string }) {
  const [way, setWay] = useState<(typeof WAYS)[number]>("Prompt");
  const [language, setLanguage] = useState<keyof typeof LANGUAGES>("Python");
  const key = secret ?? "YOUR_KEY";
  return (
    <Tabs names={WAYS} chosen={way} choose={setWay} label="Ways to connect">
      <p className="mb-5 max-w-prose text-sm text-soft">{ABOUT[way]}</p>
      {way === "Prompt" && <Code title="For your coding agent" text={prompt()} wrap />}
      {way === "API" && (
        <Tabs
          names={Object.keys(LANGUAGES) as (keyof typeof LANGUAGES)[]}
          chosen={language}
          choose={setLanguage}
          label="Languages"
        >
          <Code title={language} text={LANGUAGES[language]()} />
        </Tabs>
      )}
      {way === "MCP" && (
        <div className="space-y-4">
          <Code title="Claude Code, in a terminal" text={claudeCode(key)} />
          <Code title="Cursor, in .cursor/mcp.json" text={cursor(key)} />
        </div>
      )}
    </Tabs>
  );
}
