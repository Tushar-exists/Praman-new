import { type FormEvent, useEffect, useState } from "react";
import { type About, call, type ModelChoice } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, FIELD, Label } from "../ui/basics";
import { useProject } from "./Shell";

const NAMES: Record<string, string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  google: "Google Gemini",
  groq: "Groq",
  mistral: "Mistral",
  openrouter: "OpenRouter",
  own: "This server's own model",
};

/** Asks for the user's own language model. The key goes to the server for one job, and is not kept
 * there or in the browser. */
export function ModelForm({ action, path, done }: { action: string; path: string; done: () => void }) {
  const { secret, jobs } = useProject();
  const about = useData<About>("", "/about");
  const [choice, setChoice] = useState<ModelChoice>({ provider: "openai", model: "", api_key: "" });
  const [models, setModels] = useState<string[]>();
  const loading = useAction();
  const starting = useAction();
  const change = (part: Partial<ModelChoice>) => {
    setChoice({ ...choice, model: "", ...part });
    if (!("model" in part)) setModels(undefined);
  };
  const providers = about.data?.providers ?? [];
  const own = providers.includes("own");
  useEffect(() => {
    if (own) setChoice({ provider: "own", model: "", api_key: "" });
  }, [own]);

  const find = () =>
    loading.run(async () => {
      const found = await call<string[]>(secret, "/language-models", { body: choice });
      setModels(found);
      setChoice({ ...choice, model: found[0] ?? "" });
    });

  return (
    <form
      className="space-y-4"
      onSubmit={async (event: FormEvent) => {
        event.preventDefault();
        if (!models) return find();
        if (await starting.run(() => jobs.start(path, choice))) done();
      }}
    >
      <Label text="Provider">
        <select
          value={choice.provider}
          onChange={(event) => change({ provider: event.target.value })}
          className={`${FIELD} h-10`}
        >
          {providers.map((name) => (
            <option key={name} value={name}>
              {NAMES[name] ?? name}
            </option>
          ))}
        </select>
      </Label>
      {choice.provider !== "own" && (
        <Label
          text="Your API key for this provider"
          hint="Used for this job only. Praman never saves it and never logs it. The provider bills you for the calls."
        >
          <input
            type="password"
            autoComplete="off"
            required
            value={choice.api_key}
            onChange={(event) => change({ api_key: event.target.value })}
            className={FIELD}
          />
        </Label>
      )}
      {models && (
        <Label text="Model" hint="A small, cheap model is usually enough.">
          <select
            required
            value={choice.model}
            onChange={(event) => change({ model: event.target.value })}
            className={`${FIELD} h-10`}
          >
            {models.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </Label>
      )}
      <Alarm>{loading.error ?? starting.error}</Alarm>
      <div className="flex justify-end">
        <Button kind="main" type="submit" busy={loading.busy || starting.busy} disabled={Boolean(jobs.running)}>
          {models ? action : "Next: choose a model"}
        </Button>
      </div>
    </form>
  );
}
