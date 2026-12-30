import type { ReactNode } from "react";
import { choose, SAMPLE } from "../keys";
import { go } from "../router";

/** Opens a page of the sample project, whichever key was chosen before. */
export function SampleLink({ path, children }: { path: string; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={() => {
        choose(SAMPLE.id);
        go(path);
      }}
      className="inline-flex items-center gap-1 font-medium text-ink underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
    >
      {children}
    </button>
  );
}
