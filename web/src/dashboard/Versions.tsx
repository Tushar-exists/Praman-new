import { call, type Run, type Runs, type Version } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, Chip, Panel, Ready } from "../ui/basics";
import { Pipeline } from "../ui/Pipeline";
import { changes, count, when } from "../ui/text";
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
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-prose text-sm text-soft">
          Every save makes a new version. Old ones never change, so you can always go back.
        </p>
        {!readOnly && <Button onClick={openSettings}>Change settings</Button>}
      </div>
      <Alarm>{error}</Alarm>
      <Ready from={versions}>
        {(all) => (
          <ol className="space-y-3">
            {all.map((version, i) => {
              const before = all[i + 1];
              const latest = runs.data?.runs.find((one) => one.version === version.number);
              const changed = before ? changes(version.settings, before.settings) : ["First settings"];
              return (
                <li key={version.number}>
                  <Panel className={version.active ? "!border-ink/40" : ""}>
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                      <p className="mr-1 text-lg font-semibold tracking-tight">Version {version.number}</p>
                      {(changed.length ? changed : ["No change"]).map((one) => (
                        <Chip key={one}>{one}</Chip>
                      ))}
                      <div className="ml-auto">
                        {version.active ? (
                          <span className="flex h-8 items-center gap-2 text-[13px] font-medium">
                            <span className="size-1.5 rounded-full bg-ink" aria-hidden />
                            In use
                          </span>
                        ) : (
                          !readOnly && (
                            <Button busy={busy} onClick={() => use(version.number)}>
                              Use this version
                            </Button>
                          )
                        )}
                      </div>
                    </div>
                    <div className="my-5">
                      <Pipeline settings={version.settings} />
                    </div>
                    <p className="text-[13px] text-soft">
                      {latest ? score(latest, runs.data!.fresh) : "Never tested."} Saved {when(version.created)}.
                    </p>
                  </Panel>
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
  const line = `${s.right} of ${s.right + s.wrong} answers right, on ${count(counted, "question")}`;
  return id === fresh ? `${line}.` : `${line}, when tested on ${when(created)}.`;
}
