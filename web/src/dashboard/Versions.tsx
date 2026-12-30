import { call, type Run, type Runs, type Version } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, Ready } from "../ui/basics";
import { changes, count, inWords, when } from "../ui/text";
import { useProject } from "./Shell";

export function Versions() {
  const { secret, info, readOnly, openSettings } = useProject();
  const versions = useData<Version[]>(secret, "/versions");
  const runs = useData<Runs>(secret, "/runs");
  const { busy, error, run } = useAction();
  const use = (number: number) =>
    run(async () => {
      await call(secret, `/versions/${number}/use`, { method: "POST" });
      await Promise.all([versions.reload(), info.reload()]);
    });
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-prose text-sm text-soft">
          Every save makes a new version. Old ones never change, so you can always go back.
        </p>
        {!readOnly && <Button onClick={openSettings}>Change settings</Button>}
      </div>
      <Alarm>{error}</Alarm>
      <Ready from={versions}>
        {(all) => (
          <ol className="divide-y divide-line border-y border-line">
            {all.map((version, i) => {
              const before = all[i + 1];
              const latest = runs.data?.runs.find((one) => one.version === version.number);
              return (
                <li key={version.number} className="grid gap-x-6 gap-y-3 py-5 text-sm sm:grid-cols-[4rem_1fr_auto]">
                  <p className="font-mono font-medium">v{version.number}</p>
                  <div className="space-y-1">
                    <p className="font-medium">
                      {before ? changes(version.settings, before.settings).join(", ") || "No change" : "Start"}
                    </p>
                    <p className="text-soft">{inWords(version.settings)}</p>
                    <p className="text-[13px] text-soft">
                      {when(version.created)}. {latest ? score(latest, runs.data!.fresh) : "Never tested."}
                    </p>
                  </div>
                  {version.active ? (
                    <span className="flex h-9 items-center font-medium">In use</span>
                  ) : (
                    !readOnly && (
                      <Button busy={busy} onClick={() => use(version.number)}>
                        Use this version
                      </Button>
                    )
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </Ready>
    </div>
  );
}

function score({ id, score: s, counted, created }: Run, fresh: number | null): string {
  const good = s.right + s.refused;
  const line = `${good} of ${count(counted, "question")} handled right, ${s.wrong} wrong`;
  return id === fresh ? `${line}.` : `${line}, when tested on ${when(created)}.`;
}
