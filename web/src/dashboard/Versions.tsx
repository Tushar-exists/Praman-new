import { call, type Run, type Runs, type Version } from "../api";
import { useAction, useData } from "../data";
import { Ago, Alarm, Button, Chip, Fold, Panel, Ready } from "../ui/basics";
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
          <Panel flush>
            <ol className="divide-y divide-ink/8 text-[13px]">
              {all.map((version, i) => {
                const before = all[i + 1];
                const latest = runs.data?.runs.find((one) => one.version === version.number);
                const changed = before ? changes(version.settings, before.settings) : ["First settings"];
                return (
                  <li key={version.number} className="flex flex-wrap items-start gap-x-5 gap-y-3 px-5 py-4">
                    <p className="w-20 pt-1.5 text-sm font-semibold">Version {version.number}</p>
                    <div className="min-w-0 flex-1 basis-64 space-y-1.5">
                      <p className="flex flex-wrap gap-1.5 pt-1">
                        {(changed.length ? changed : ["No change"]).map((one) => (
                          <Chip key={one}>{one}</Chip>
                        ))}
                      </p>
                      <p className="text-soft">
                        {latest ? score(latest, runs.data!.fresh) : "Never tested."} Saved <Ago at={version.created} />.
                      </p>
                      <Fold label="How it searches" className="text-soft">
                        <div className="pt-3 text-ink">
                          <Pipeline settings={version.settings} />
                        </div>
                      </Fold>
                    </div>
                    {version.active ? (
                      <span className="flex h-8 items-center gap-2 font-medium">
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
                  </li>
                );
              })}
            </ol>
          </Panel>
        )}
      </Ready>
    </div>
  );
}

function score({ id, score: s, counted, created }: Run, fresh: number | null): string {
  const line = `${s.right} of ${s.right + s.wrong} answers right, on ${count(counted, "question")}`;
  return id === fresh ? `${line}.` : `${line}, when tested on ${when(created)}.`;
}
