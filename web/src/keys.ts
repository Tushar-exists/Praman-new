import { useSyncExternalStore } from "react";

/** The keys that this browser knows. The server keeps only their hashes. */
export type SavedKey = { id: string; name: string; secret: string };
type Saved = { keys: SavedKey[]; current: string };

export const SAMPLE: SavedKey = {
  id: "sample",
  name: "Sample: Apollo 11",
  secret: "pk_sample",
};
const PLACE = "praman-keys";
const listeners = new Set<() => void>();
let saved = read();

function read(): Saved {
  try {
    const found = JSON.parse(localStorage.getItem(PLACE) ?? "");
    if (Array.isArray(found.keys)) return found;
  } catch {
    // Nothing saved yet, or the browser blocks storage.
  }
  return { keys: [], current: SAMPLE.id };
}

function save(next: Saved): void {
  saved = next;
  try {
    localStorage.setItem(PLACE, JSON.stringify(next));
  } catch {
    // The key still works until the page is closed.
  }
  listeners.forEach((listener) => listener());
}

addEventListener("storage", (event) => {
  if (event.key !== PLACE) return;
  saved = read();
  listeners.forEach((listener) => listener());
});

export function useKeys() {
  const { keys, current } = useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
    () => saved,
  );
  return { keys, current: keys.find((key) => key.id === current) ?? SAMPLE };
}

export const choose = (id: string) => save({ ...saved, current: id });

export const remember = (key: SavedKey) =>
  save({ keys: [...saved.keys.filter((other) => other.id !== key.id), key], current: key.id });

export const forget = (id: string) =>
  save({ keys: saved.keys.filter((key) => key.id !== id), current: SAMPLE.id });
