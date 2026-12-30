export interface Saved {
  name: string;
  key: string;
}

const PLACE = "praman.projects";

/** Keys stay in this browser. Storage can be switched off, and then they last until the tab closes. */
export function load(): Saved[] {
  try {
    const found = JSON.parse(localStorage.getItem(PLACE) ?? "[]");
    return Array.isArray(found) ? found.filter((p) => typeof p?.key === "string" && typeof p?.name === "string") : [];
  } catch {
    return [];
  }
}

export function save(projects: Saved[]): void {
  try {
    localStorage.setItem(PLACE, JSON.stringify(projects));
  } catch {
    // Nothing to do: the list in memory still works.
  }
}
