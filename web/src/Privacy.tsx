import type { About } from "./api";
import { useData } from "./data";
import { to } from "./router";
import { Ready } from "./ui/basics";
import { Logo } from "./ui/Logo";

/** What this server keeps, for how long, and who to ask. It describes the code, so change both. */
export function Privacy() {
  const about = useData<About>("", "/about");
  return (
    <main className="mx-auto max-w-2xl px-4 pt-6 pb-24">
      <title>Privacy · Praman</title>
      <a {...to("/")} aria-label="Praman, home page">
        <Logo />
      </a>
      <h1 className="mt-16 text-4xl font-semibold">What this server keeps</h1>
      <Ready from={about}>
        {(server) => (
          <dl className="mt-10 divide-y divide-line border-y border-line">
            {facts(server).map(([name, text]) => (
              <div key={name} className="py-5">
                <dt className="font-medium">{name}</dt>
                <dd className="mt-1 text-[15px] text-soft">{text}</dd>
              </div>
            ))}
          </dl>
        )}
      </Ready>
    </main>
  );
}

const facts = (server: About): [name: string, text: string][] => [
  [
    "For each project",
    "The text of its documents, its settings, its test questions, and its latest questions with their answers. Of the key itself, only a fingerprint.",
  ],
  [
    "Who can read it",
    `Whoever has the key, and whoever runs this server.${server.public ? " It is a shared server, so don't upload private documents: for those, run Praman yourself." : ""}`,
  ],
  [
    "How long",
    `Until you delete the project in the dashboard. That removes everything at once.${server.keep_days ? ` A project that nobody uses for ${server.keep_days} days is deleted too.` : ""} If whoever runs this server makes backups, a copy can stay in those for longer.`,
  ],
  [
    "What leaves the server",
    "Nothing, unless you let a language model write test questions or build the graph. Then passages of your documents go to the provider you chose, with your own model key. Praman uses that key for the one job and never saves it.",
  ],
  [
    "About visitors",
    "No accounts, no cookies, no tracking. Your keys are saved in your own browser. Your network address is held in memory for up to a day, to limit how much one visitor can use.",
  ],
  ["Questions, or something to report", server.contact ?? "Ask whoever runs this server."],
];
