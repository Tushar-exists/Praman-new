import { expect, test } from "vitest";
import { pieces } from "./quote";

const marked = (text: string, answer: string) => {
  const start = [...text.slice(0, text.indexOf(answer))].length;
  return pieces(text, [start, start + [...answer].length]);
};

test("marks the answer and the sentence around it", () => {
  expect(marked("Tea is old. It came from China first. It spread.", "China")).toEqual([
    { text: "Tea is old. ", mark: null }, { text: "It came from ", mark: "sentence" },
    { text: "China", mark: "answer" }, { text: " first.", mark: "sentence" }, { text: " It spread.", mark: null },
  ]);
});

test("a full stop inside a number doesn't end the sentence", () => {
  expect(marked("Growth was 3.5 percent in May.", "May").find((p) => p.mark === "sentence")?.text).toBe("Growth was 3.5 percent in ");
});

test("Hindi sentences end at a danda", () => {
  expect(marked("यह पहला है। चाय यहाँ है। बस।", "चाय").map((p) => p.mark)).toEqual([null, "answer", "sentence", null]);
});

test("characters that JavaScript counts twice don't shift the mark", () => {
  expect(marked("🍵🍵 Chai is hot.", "hot").find((p) => p.mark === "answer")?.text).toBe("hot");
});

test("a refusal marks nothing", () => expect(pieces("Some text.", null)).toEqual([{ text: "Some text.", mark: null }]));
