import { Search } from "lucide-react";
import { useDeferredValue, useState } from "react";
import type { Graph, ThingLink } from "../api";
import { useData } from "../data";
import { Button, Dialog, Empty, FIELD, Panel, Ready } from "../ui/basics";
import { count } from "../ui/text";
import { GraphPicture } from "./GraphPicture";
import { useAfterJob } from "./jobs";
import { ModelForm } from "./ModelForm";
import { useProject } from "./Shell";

export function GraphPage() {
  const { secret, readOnly, jobs } = useProject();
  const [search, setSearch] = useState("");
  const wanted = useDeferredValue(search);
  const graph = useData<Graph>(secret, `/graph?search=${encodeURIComponent(wanted)}`);
  const [last, setLast] = useState<Graph>();
  const [thing, setThing] = useState<number>();
  const [building, setBuilding] = useState(false);
  useAfterJob(graph.reload);
  if (graph.data && graph.data !== last) setLast(graph.data);
  // While a search loads, the old picture stays.
  const shown = { ...graph, data: graph.data ?? last };

  return (
    <>
      <Ready from={shown}>
        {(found) => {
          const build = !readOnly && found.unread > 0 && (
            <Button kind="main" disabled={Boolean(jobs.running)} onClick={() => setBuilding(true)}>
              {found.links ? "Read the new passages" : "Build the graph"}
            </Button>
          );
          if (found.links === 0) {
            return (
              <Panel>
                <Empty title="No graph yet" action={build}>
                {found.unread || readOnly
                  ? "A language model reads your documents and notes how things are connected: who leads what, what belongs where. Praman then follows those links to answer questions that need two places at once."
                  : "Add a document first. Then a graph can be built from it."}
                </Empty>
              </Panel>
            );
          }
          return (
            <Panel flush className="overflow-hidden">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-ink/8 p-2.5">
                <div className="relative w-full sm:w-64">
                  <Search className="absolute top-2.5 left-3 size-4 text-soft" aria-hidden />
                  <input
                    aria-label="Find a thing"
                    placeholder="Find a thing"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    className={`${FIELD} !pl-9`}
                  />
                </div>
                <p className="mr-auto px-1 text-[13px] text-soft">
                  {count(found.things, "thing")}, {count(found.links, "link")}
                  {found.things > found.shown.things.length && ". The best connected are shown"}
                </p>
                {build}
              </div>
              <div className="grid lg:grid-cols-[1fr_20rem]">
                {found.shown.things.length ? (
                  <GraphPicture {...found.shown} chosen={thing ?? found.shown.things[0].id} choose={setThing} />
                ) : (
                  <Empty title="Nothing found">No thing in the graph has this in its name.</Empty>
                )}
                <div className="border-ink/8 max-lg:border-t lg:relative lg:border-l">
                  <div className="overflow-auto p-5 lg:absolute lg:inset-0">
                    <Links thing={thing ?? found.shown.things[0]?.id} choose={setThing} />
                  </div>
                </div>
              </div>
            </Panel>
          );
        }}
      </Ready>
      {building && (
        <Dialog title="Build the knowledge graph" close={() => setBuilding(false)}>
          <p className="mb-5 text-sm text-soft">
            Your language model reads {count(last?.unread ?? 0, "passage")} in about{" "}
            {count(last?.calls ?? 0, "call")}. Praman drops every link whose two ends are not both in the passage.
          </p>
          <ModelForm action="Build" path="/graph" done={() => setBuilding(false)} />
        </Dialog>
      )}
    </>
  );
}

function Links({ thing, choose }: { thing?: number; choose: (id: number) => void }) {
  const { secret } = useProject();
  const links = useData<ThingLink[]>(thing ? secret : undefined, `/graph/things/${thing}`);
  if (!thing) {
    return <p className="text-[13px] text-soft">Choose a thing to see its links, and the passage behind each one.</p>;
  }
  return (
    <Ready from={links}>
      {(all) => (
        <ul className="-my-3.5 divide-y divide-ink/8 text-[13px]">
          {all.map((link) => (
            <li key={`${link.source_id} ${link.relation} ${link.target_id} ${link.text}`} className="py-3.5">
              <p className="leading-5">
                <Thing id={link.source_id} name={link.source} at={thing} choose={choose} />{" "}
                <span className="text-soft">{link.relation}</span>{" "}
                <Thing id={link.target_id} name={link.target} at={thing} choose={choose} />
              </p>
              <details className="mt-1.5 text-[13px] text-soft">
                <summary>{link.document}</summary>
                <p dir="auto" className="mt-1.5 leading-relaxed whitespace-pre-line">
                  {link.text}
                </p>
              </details>
            </li>
          ))}
        </ul>
      )}
    </Ready>
  );
}

function Thing(props: { id: number; name: string; at: number; choose: (id: number) => void }) {
  if (props.id === props.at) return <bdi className="font-semibold">{props.name}</bdi>;
  return (
    <button
      type="button"
      onClick={() => props.choose(props.id)}
      className="text-left font-medium underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
    >
      <bdi>{props.name}</bdi>
    </button>
  );
}
