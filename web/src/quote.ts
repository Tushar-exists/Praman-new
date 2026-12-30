export interface Piece {
  text: string;
  mark: "answer" | "sentence" | null;
}

const ENDS = /[.!?।](?=\s|$)/g;

/** Cuts a passage into the answer, the rest of its sentence, and everything else. */
export function pieces(text: string, quote: [number, number] | null): Piece[] {
  if (!quote) return [{ text, mark: null }];
  // Python counts whole characters. JavaScript counts some, such as emoji, as two.
  const characters = [...text];
  const start = characters.slice(0, quote[0]).join("").length;
  const end = characters.slice(0, quote[1]).join("").length;
  const stops = [...text.matchAll(ENDS)].map((m) => m.index + 1);
  const from = stops.filter((stop) => stop <= start).at(-1) ?? 0;
  const to = stops.find((stop) => stop >= end) ?? text.length;
  const lead = from + (text.slice(from).match(/^\s*/)?.[0].length ?? 0);
  return ([
    { text: text.slice(0, lead), mark: null },
    { text: text.slice(lead, start), mark: "sentence" },
    { text: text.slice(start, end), mark: "answer" },
    { text: text.slice(end, to), mark: "sentence" },
    { text: text.slice(to), mark: null },
  ] as Piece[]).filter((piece) => piece.text);
}
