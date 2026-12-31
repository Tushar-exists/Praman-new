import type { Doc } from "../api";
import { useData } from "../data";
import { to } from "../router";
import { Empty, look, Panel } from "../ui/basics";
import { CheckDraft, SAMPLE_DRAFT } from "../ui/CheckDraft";
import { useProject } from "./Shell";

export function CheckPage() {
  const { secret, readOnly } = useProject();
  const documents = useData<Doc[]>(secret, "/documents");
  if (documents.data?.length === 0) {
    return (
      <Panel>
        <Empty
          title="There is nothing to check against yet"
          action={
            <a {...to("/app/documents")} className={look("main")}>
              Add a document
            </a>
          }
        >
          Add the files that your text quotes. Then paste the text here.
        </Empty>
      </Panel>
    );
  }
  return (
    <div className="space-y-5">
      <p className="max-w-prose px-1 text-sm text-soft">
        Did your AI, or you, quote the documents correctly? Every text between quotation marks is looked up word for word.
        This uses no AI, so it gives the same result every time.
      </p>
      <CheckDraft secret={secret} start={readOnly ? SAMPLE_DRAFT : ""} />
    </div>
  );
}
