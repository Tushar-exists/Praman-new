import { useMemo } from "react";
import type { Graph } from "../api";

const WIDTH = 760;
const HEIGHT = 560;

type Spot = { id: number; name: string; links: number; x: number; y: number };

/** A small force layout: links pull, things push each other away, and all drift to the middle. */
function place({ things, links }: Graph["shown"]): Map<number, Spot> {
  // Starting on a spiral, and never at random, gives the same picture for the same graph.
  const spots = things.map((thing, i): Spot => {
    const [angle, far] = [i * 2.4, 14 * Math.sqrt(i + 0.5)];
    return { ...thing, x: Math.cos(angle) * far, y: Math.sin(angle) * far };
  });
  const found = new Map(spots.map((spot) => [spot.id, spot]));
  const room = Math.sqrt((WIDTH * HEIGHT) / Math.max(1, spots.length)) * 0.75;
  for (let round = 0; round < 220; round++) {
    const heat = 14 * (1 - round / 220);
    const push = new Map(spots.map((spot) => [spot, { x: -spot.x * 0.04, y: -spot.y * 0.06 }]));
    for (const [i, a] of spots.entries()) {
      for (const b of spots.slice(i + 1)) {
        const [x, y] = [a.x - b.x, a.y - b.y];
        const far = Math.max(1, x * x + y * y);
        const force = (room * room) / far;
        push.get(a)!.x += x * force * 0.05;
        push.get(a)!.y += y * force * 0.05;
        push.get(b)!.x -= x * force * 0.05;
        push.get(b)!.y -= y * force * 0.05;
      }
    }
    for (const { source, target } of links) {
      const [a, b] = [found.get(source)!, found.get(target)!];
      const pull = Math.hypot(a.x - b.x, a.y - b.y) / (room * 14);
      for (const [from, to] of [
        [a, b],
        [b, a],
      ]) {
        push.get(from)!.x += (to.x - from.x) * pull;
        push.get(from)!.y += (to.y - from.y) * pull;
      }
    }
    for (const [spot, { x, y }] of push) {
      const far = Math.hypot(x, y) || 1;
      spot.x += (x / far) * Math.min(far, heat);
      spot.y += (y / far) * Math.min(far, heat);
    }
  }
  const reachX = Math.max(1, ...spots.map((spot) => Math.abs(spot.x)));
  const reachY = Math.max(1, ...spots.map((spot) => Math.abs(spot.y)));
  for (const spot of spots) {
    spot.x = WIDTH / 2 + (spot.x / reachX) * (WIDTH / 2 - 60);
    spot.y = HEIGHT / 2 + (spot.y / reachY) * (HEIGHT / 2 - 30);
  }
  return found;
}

export function GraphPicture(props: Graph["shown"] & { chosen?: number; choose: (id: number) => void }) {
  const { things, links, chosen } = props;
  const spots = useMemo(() => place({ things, links }), [things, links]);
  const near = new Set(
    links.flatMap(({ source, target }) => (source === chosen || target === chosen ? [source, target] : [])),
  );
  const named = new Set([...spots.keys()].slice(0, 22)); // the best connected ones come first
  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="group"
      aria-label="The knowledge graph"
      className="w-full rounded-xl border border-line"
    >
      {links.map(({ source, relation, target }) => {
        const [a, b] = [spots.get(source)!, spots.get(target)!];
        const on = source === chosen || target === chosen;
        return (
          <line
            key={`${source} ${relation} ${target}`}
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            className={on ? "stroke-ink" : "stroke-ink/15"}
          />
        );
      })}
      {[...spots.values()].map(({ id, name, x, y, links: size }) => {
        const strong = id === chosen || near.has(id);
        return (
          <g
            key={id}
            role="button"
            tabIndex={0}
            aria-label={`${name}, ${size} links`}
            aria-pressed={id === chosen}
            onClick={() => props.choose(id)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" && event.key !== " ") return;
              event.preventDefault();
              props.choose(id);
            }}
            className={`cursor-pointer ${chosen && !strong ? "opacity-35" : ""}`}
          >
            <circle cx={x} cy={y} r={14} fill="transparent" />
            <circle
              cx={x}
              cy={y}
              r={3 + Math.min(7, Math.sqrt(size) * 1.5)}
              className={strong ? "fill-ink" : "fill-white stroke-ink/60"}
              strokeWidth={1.5}
            />
            {(named.has(id) || strong) && (
              <text
                x={x}
                y={y - 12}
                textAnchor="middle"
                className="fill-ink stroke-white text-[11px] font-medium"
                strokeWidth={4}
                paintOrder="stroke"
              >
                {name.length > 28 ? `${name.slice(0, 27)}…` : name}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
