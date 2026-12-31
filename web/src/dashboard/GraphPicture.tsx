import { useMemo } from "react";
import type { Graph } from "../api";

const WIDTH = 1000;
const HEIGHT = 680;
const ROUNDS = 320;

type Spot = { id: number; name: string; links: number; x: number; y: number };

/** A small force layout: links pull their two ends together, all things push each other away, and
 * everything drifts to the middle. It never starts at random, so a graph always looks the same. */
function place({ things, links }: Graph["shown"]): Map<number, Spot> {
  const joined = new Set(links.flatMap(({ source, target }) => [source, target]));
  const spots = things
    .filter((thing) => joined.has(thing.id) || links.length === 0)
    .map((thing, i): Spot => {
      const [angle, far] = [i * 2.4, 18 * Math.sqrt(i + 0.5)];
      return { ...thing, x: Math.cos(angle) * far, y: Math.sin(angle) * far };
    });
  const found = new Map(spots.map((spot) => [spot.id, spot]));
  for (let round = 0; round < ROUNDS; round++) {
    const heat = 16 * (1 - round / ROUNDS) ** 1.4;
    const push = new Map(spots.map((spot) => [spot, { x: -spot.x * 0.05, y: -spot.y * 0.075 }]));
    for (const [i, a] of spots.entries()) {
      for (const b of spots.slice(i + 1)) {
        const [x, y] = [a.x - b.x, a.y - b.y];
        const force = 900 / Math.max(30, x * x + y * y);
        push.get(a)!.x += x * force;
        push.get(a)!.y += y * force;
        push.get(b)!.x -= x * force;
        push.get(b)!.y -= y * force;
      }
    }
    for (const { source, target } of links) {
      const [a, b] = [found.get(source)!, found.get(target)!];
      const far = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const pull = ((far - 42) / far) * 0.35;
      push.get(a)!.x += (b.x - a.x) * pull;
      push.get(a)!.y += (b.y - a.y) * pull;
      push.get(b)!.x += (a.x - b.x) * pull;
      push.get(b)!.y += (a.y - b.y) * pull;
    }
    for (const [spot, { x, y }] of push) {
      const far = Math.hypot(x, y) || 1;
      spot.x += (x / far) * Math.min(far, heat);
      spot.y += (y / far) * Math.min(far, heat);
    }
  }
  fit(spots);
  return found;
}

/** Fills the picture, and keeps the shape. */
function fit(spots: Spot[]): void {
  const [xs, ys] = [spots.map((spot) => spot.x), spots.map((spot) => spot.y)];
  const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const scale = Math.min((WIDTH - 180) / (right - left || 1), (HEIGHT - 110) / (bottom - top || 1), 3);
  for (const spot of spots) {
    spot.x = WIDTH / 2 + (spot.x - (left + right) / 2) * scale;
    spot.y = HEIGHT / 2 + 14 + (spot.y - (top + bottom) / 2) * scale;
  }
}

const short = (name: string) => (name.length > 26 ? `${name.slice(0, 25)}…` : name);
const size = (spot: Spot) => 3.5 + Math.min(8, Math.sqrt(spot.links) * 1.6);

/** Names the best connected things first, and leaves out a name that would cover another one. */
function named(spots: Spot[], always: Set<number>): Spot[] {
  const taken: [number, number, number, number][] = [];
  return [...spots]
    .sort((a, b) => Number(always.has(b.id)) - Number(always.has(a.id)) || b.links - a.links)
    .filter((spot) => {
      const half = short(spot.name).length * 3.3 + 5;
      const y = spot.y - size(spot) - 9;
      const box = [spot.x - half, y - 9, spot.x + half, y + 7] as [number, number, number, number];
      const free = taken.every(([l, t, r, b]) => box[2] < l || box[0] > r || box[3] < t || box[1] > b);
      if (free) taken.push(box);
      return free;
    });
}

const ARROWS: Record<string, [x: number, y: number]> = {
  ArrowRight: [1, 0],
  ArrowLeft: [-1, 0],
  ArrowDown: [0, 1],
  ArrowUp: [0, -1],
};

/** The nearest thing in the direction of an arrow key. The whole graph is one stop for Tab. */
function beside(from: Spot, key: string, all: Spot[]): Spot | undefined {
  if (!(key in ARROWS)) return undefined;
  const [x, y] = ARROWS[key];
  const far = (to: Spot) => {
    const ahead = (to.x - from.x) * x + (to.y - from.y) * y;
    const aside = Math.abs((to.x - from.x) * y) + Math.abs((to.y - from.y) * x);
    return ahead > 0 ? ahead + aside * 2 : Infinity;
  };
  const next = all.reduce((best, to) => (far(to) < far(best) ? to : best), from);
  return next === from ? undefined : next;
}

export function GraphPicture(props: Graph["shown"] & { chosen?: number; choose: (id: number) => void }) {
  const { things, links, chosen } = props;
  const spots = useMemo(() => place({ things, links }), [things, links]);
  const near = useMemo(
    () =>
      new Set(links.flatMap(({ source, target }) => (source === chosen || target === chosen ? [source, target] : []))),
    [links, chosen],
  );
  const active = chosen !== undefined && spots.has(chosen);
  const labels = named([...spots.values()], near).filter((spot) => !active || near.has(spot.id));
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="group" aria-label="The knowledge graph" className="w-full">
      {links.map(({ source, relation, target }) => {
        const [a, b] = [spots.get(source)!, spots.get(target)!];
        const on = source === chosen || target === chosen;
        const [bendX, bendY] = [(a.x + b.x) / 2 + (b.y - a.y) * 0.08, (a.y + b.y) / 2 - (b.x - a.x) * 0.08];
        return (
          <path
            key={`${source} ${relation} ${target}`}
            d={`M${a.x} ${a.y}Q${bendX} ${bendY} ${b.x} ${b.y}`}
            fill="none"
            strokeWidth={on ? 1.5 : 1}
            className={`transition-[stroke] duration-200 ${on ? "stroke-ink" : active ? "stroke-ink/6" : "stroke-ink/16"}`}
          />
        );
      })}
      {[...spots.values()].map((spot) => {
        const on = !active || near.has(spot.id) || spot.id === chosen;
        return (
          <g
            key={spot.id}
            id={`thing${spot.id}`}
            role="button"
            tabIndex={spot.id === chosen ? 0 : -1}
            aria-label={`${spot.name}, ${spot.links} links`}
            aria-pressed={spot.id === chosen}
            onClick={() => props.choose(spot.id)}
            onKeyDown={(event) => {
              const next = beside(spot, event.key, [...spots.values()]);
              if (!next) return;
              event.preventDefault();
              props.choose(next.id);
              document.getElementById(`thing${next.id}`)?.focus();
            }}
            className="group cursor-pointer"
          >
            <title>{spot.name}</title>
            <circle cx={spot.x} cy={spot.y} r={15} fill="transparent" />
            <circle
              cx={spot.x}
              cy={spot.y}
              r={size(spot) + (spot.id === chosen ? 2 : 0)}
              strokeWidth={2}
              className={`stroke-white transition-[fill] duration-200 group-hover:fill-ink ${
                spot.id === chosen ? "fill-ink" : on ? "fill-ink/70" : "fill-ink/12"
              }`}
            />
          </g>
        );
      })}
      <g aria-hidden className="pointer-events-none">
        {labels.map((spot) => (
          <text
            key={spot.id}
            x={spot.x}
            y={spot.y - size(spot) - 6}
            textAnchor="middle"
            strokeWidth={4}
            paintOrder="stroke"
            className={`stroke-white text-[12px] ${spot.links > 7 || near.has(spot.id) ? "fill-ink font-semibold" : "fill-ink/60 font-medium"}`}
          >
            {short(spot.name)}
          </text>
        ))}
      </g>
    </svg>
  );
}
